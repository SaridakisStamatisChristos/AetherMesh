"""CPU view primitives and scientific slice calculations."""
import math
import numpy as np
from shapely.geometry import Polygon
from shapely import union_all
from .contracts import require, MeshError
from .topology import oriented_incidence, EDGES
from .quality import quality, affine
from .validate import validate

MAX_PRIMITIVES=100_000

def view_data(mesh,max_primitives=MAX_PRIMITIVES):
    require(type(max_primitives) is int and 1<=max_primitives<=MAX_PRIMITIVES,"view budget")
    try:q=quality(mesh);rows={r["id"]:r for r in q["rows"]};metric=q["metric"];aggregate=q["aggregate"]
    except MeshError:
        rows={};metric="unavailable";aggregate={}
    # Retain every cell implicated by the integrity audit, not merely low quality.
    audit=validate(mesh)
    issues=audit.get("issues",{})
    incident=oriented_incidence(mesh)
    bad=set(issues.get("invalid_cells",()))|set(issues.get("invalid_polygons",()))|set(issues.get("repeated_vertices",()))|set(audit.get("uncertified_cells",()))
    for name in ("duplicate_cells","overlapping_cells","nonconforming_contacts"):
        for pair in issues.get(name,()):bad.update(pair[:2])
    for name in ("nonmanifold","orientation_conflicts"):
        for key in issues.get(name,()):bad.update(e[0] for e in incident.get(key,()))
    if "issues" not in audit:bad.update(map(int,mesh.cell_ids))
    for cid in bad:rows.setdefault(cid,{})["invalid"]=True
    lookup={int(i):j for j,i in enumerate(mesh.point_ids)}
    cell_index={int(i):j for j,i in enumerate(mesh.cell_ids)}
    groups={};regions={}
    for g in mesh.groups:
        if g.dimension==mesh.dimension-1:
            for k in g.members:groups.setdefault(k,[]).append(g.id)
        elif g.dimension==mesh.dimension:
            for k in g.members:regions.setdefault(k,[]).append(g.id)
    primitives=[]
    if mesh.dimension==3:
        for key,entries in incident.items():
            for cid,face,_ in entries:
                if len(entries)==1 or rows.get(cid,{}).get("invalid",False):
                    primitives.append((cid,tuple(lookup[i] for i in face),groups.get(key,[])))
    else:
        primitives=[(int(i),tuple(map(int,c)),[]) for i,c in zip(mesh.cell_ids,mesh.cells)]
    invalid=[p for p in primitives if rows.get(p[0],{}).get("invalid",False)]
    require(len(invalid)<=max_primitives,"too many invalid primitives for diagnostic view","resource_limit")
    good=[p for p in primitives if not rows.get(p[0],{}).get("invalid",False)]
    remaining=max_primitives-len(invalid)
    stride=max(1,math.ceil(len(good)/remaining)) if remaining else len(good)+1
    visible=invalid+(good[::stride] if remaining else [])
    vertex_indices=sorted({i for _,ids,_ in visible for i in ids}|{lookup[i] for i in issues.get("isolated_points",())})
    remap={i:j for j,i in enumerate(vertex_indices)}
    # Optional scalar data is for display, not a transfer operation.
    scalar_fields=[f for f in mesh.fields if f.association in ("point","cell") and f.semantics!="categorical" and f.values and not isinstance(f.values[0],tuple)]
    field_views={}
    for f in scalar_fields:
        values=[]
        for cid,ids,_ in visible:
            ix=[cell_index[cid]] if f.association=="cell" else list(ids)
            values.append((f.values[ix[0]] if f.association=="cell" else math.fsum(float(f.values[i]) for i in ix)/len(ix)) if f.mask is None or all(f.mask[i] for i in ix) else None)
        valid=[x for i,x in enumerate(f.values) if f.mask is None or f.mask[i]]
        field_views[f.association+":"+f.name]={"values":values,"unit":f.unit,"min":min(valid) if valid else None,"max":max(valid) if valid else None}
    boundary=[]
    if mesh.dimension<=2:
        for key,entries in oriented_incidence(mesh).items():
            if len(entries)==1:
                ids=(key,) if mesh.dimension==1 else key
                if all(lookup[i] in remap for i in ids):boundary.append({"nodes":[remap[lookup[i]] for i in ids],"groups":groups.get(key,[])})
    return {"mesh_hash":mesh.digest,"unit":mesh.unit,"dimension":mesh.dimension,"coordinate_dimension":mesh.points.shape[1],
            "points":mesh.points[vertex_indices].tolist(),"point_ids":mesh.point_ids[vertex_indices].tolist(),"invalid_point_ids":issues.get("isolated_points",[]),"validation_status":audit["status"],
            "primitives":[{"cell_id":cid,"nodes":[remap[i] for i in ids],"groups":gs,"regions":regions.get(cid,[]),"quality":rows.get(cid,{}).get(metric),"invalid":rows.get(cid,{}).get("invalid",False)} for cid,ids,gs in visible],
            "boundary":boundary,"quality_metric":metric,"quality":aggregate,"fields":field_views,"groups":[{"id":g.id,"name":g.name,"dimension":g.dimension} for g in mesh.groups],
            "decimated":len(visible)<len(primitives),"total_primitives":len(primitives),"display_primitives":len(visible)}

def slice_mesh(mesh,axis="z",value=0.5):
    require(mesh.dimension==3 and mesh.cell_type in ("tet4","hex8"),"slice requires tetra or affine hexa volume","unsupported")
    require(axis in ("x","y","z") and type(value) in (float,int) and math.isfinite(value),"invalid slice plane")
    k="xyz".index(axis);other=[j for j in range(3) if j!=k]
    polygons=[];rows=[]
    for cid,p in zip(mesh.cell_ids,mesh.points[mesh.cells]):
        if not (p[:,k].min()<=value<=p[:,k].max()):continue
        if mesh.cell_type=="hex8":require(affine(p,"hex8"),"warped hex slice unsupported","unsupported")
        coords=set()
        for i,j in EDGES[mesh.cell_type]:
            a,b=p[i],p[j]
            if a[k]==value:coords.add(tuple(a[other]))
            if b[k]==value:coords.add(tuple(b[other]))
            if (a[k]<value<b[k]) or (b[k]<value<a[k]):
                t=(value-a[k])/(b[k]-a[k]);pt=a*(1-t)+b*t
                require(np.isfinite(pt).all(),"slice interpolation overflow","numerical_failure")
                coords.add(tuple(pt[other]))
        if len(coords)<3:continue
        center=np.mean(list(coords),axis=0)
        ring=sorted(coords,key=lambda p:math.atan2(p[1]-center[1],p[0]-center[0]))
        poly=Polygon(ring)
        if poly.area>0:
            require(poly.is_valid,"invalid slice polygon","numerical_failure")
            polygons.append(poly);rows.append({"cell_id":int(cid),"points":[list(v) for v in ring],"area":poly.area})
        require(len(rows)<=MAX_PRIMITIVES,"slice view budget","resource_limit")
    area=float(union_all(polygons).area) if polygons else 0.
    require(math.isfinite(area),"unrepresentable slice area","numerical_failure")
    return {"axis":axis,"value":value,"unit":mesh.unit,"area":area,"polygons":rows,"scope":"axis-aligned linear tetra/affine hex intersection; union area"}
