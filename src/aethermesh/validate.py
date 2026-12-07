"""Scientific audit separates local topology from geometric certification."""
from itertools import combinations
import numpy as np
import shapely
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
from .contracts import MeshError, require
from .quality import quality
from .topology import topology, oriented_incidence

PAIR_BUDGET=2_000_000

def planar_intersections(mesh):
    polygons=shapely.polygons(mesh.points[mesh.cells])
    invalid_mask=~shapely.is_valid(polygons)|shapely.is_empty(polygons)|(shapely.area(polygons)<=0)
    invalid=[int(mesh.cell_ids[i]) for i in np.flatnonzero(invalid_mask)]
    valid_indices=np.flatnonzero(~invalid_mask)
    polygons=polygons[valid_indices]
    if not len(polygons):return invalid,[],[]
    tree=STRtree(polygons);overlaps=[];hanging=[];pairs=0
    batch=min(256,max(1,1_000_000//len(polygons)))
    for start in range(0,len(polygons),batch):
        ij=tree.query(polygons[start:start+batch],predicate="intersects");i=ij[0]+start;j=ij[1];keep=j>i;i=i[keep];j=j[keep]
        pairs+=len(i);require(pairs<=PAIR_BUDGET,"intersection candidate budget exceeded","resource_limit")
        intersections=shapely.intersection(polygons[i],polygons[j])
        i,j=valid_indices[i],valid_indices[j]
        areas=shapely.area(intersections);empty=shapely.is_empty(intersections)
        positive=areas>0
        overlaps.extend((int(mesh.cell_ids[a]),int(mesh.cell_ids[b])) for a,b in zip(i[positive],j[positive]))
        keep=~positive&~empty
        i,j,intersections=i[keep],j[keep],intersections[keep]
        shared=(mesh.cells[i,:,None]==mesh.cells[j,None,:]).any(axis=2)
        counts=shared.sum(axis=1)
        bad=(counts==0)|(counts>2)
        for count in (1,2):
            ix=np.flatnonzero(counts==count)
            if not len(ix):continue
            coordinates=mesh.points[mesh.cells[i[ix]][shared[ix]]].reshape(-1,count,2)
            expected=shapely.points(coordinates[:,0]) if count==1 else shapely.linestrings(coordinates)
            bad[ix]=~shapely.equals(intersections[ix],expected)
        hanging.extend((int(mesh.cell_ids[a]),int(mesh.cell_ids[b])) for a,b in zip(i[bad],j[bad]))
    return invalid,sorted(overlaps),sorted(hanging)

def _validate(mesh):
    try:
        topo=topology(mesh)
        report=quality(mesh)
        repeated=[int(i) for i,c in zip(mesh.cell_ids,mesh.cells) if len(set(c))!=len(c)]
        duplicate=[];seen={}
        for i,c in zip(mesh.cell_ids,mesh.point_ids[mesh.cells]):
            key=tuple(sorted(map(int,c)))
            if key in seen:duplicate.append((seen[key],int(i)))
            else:seen[key]=int(i)
        invalid=[r["id"] for r in report["rows"] if r["invalid"]]
        uncertified=[r["id"] for r in report["rows"] if "interior_certified" in r and not r["interior_certified"] and not r["invalid"]]
        overlap=[];hanging=[];badpoly=[]
        scope="local only; arbitrary 3D intersections unchecked"
        if mesh.dimension==2 and mesh.points.shape[1]==2:
            badpoly,overlap,hanging=planar_intersections(mesh);scope="planar STRtree intersection and conformity audit"
        elif mesh.dimension==1:scope="local line incidence; geometric intersections unchecked"
        issues={"repeated_vertices":repeated,"duplicate_cells":duplicate,"invalid_cells":invalid,
                "invalid_polygons":badpoly,"isolated_points":topo["isolated_points"],"nonmanifold":topo["nonmanifold"],
                "orientation_conflicts":topo["orientation_conflicts"],"overlapping_cells":overlap,"nonconforming_contacts":hanging}
        status="topology_failure" if any(issues.values()) else "quality_rejected" if uncertified else "ok"
        b=set(topo["boundary"]);interior=set(topo["interior"])
        group_audit={}
        for g in mesh.groups:
            if g.dimension==mesh.dimension-1:
                group_audit[g.id]={"exterior":len(set(g.members)&b),"interior":len(set(g.members)&interior),"other":len(set(g.members)-b-interior)}
        surface_orientation=None
        if mesh.cell_type=="tri3" and mesh.points.shape[1]==3:
            surface_orientation={"open_edges":topo["boundary"],"closed":not topo["boundary"] and not topo["nonmanifold"],"consistent":not topo["orientation_conflicts"] and not topo["nonmanifold"],"signed_enclosed_volume":None,"outward":None}
            if surface_orientation["closed"] and surface_orientation["consistent"]:
                # Signed enclosed volume about a local origin; orientation for disconnected shells is per component.
                import math
                p=mesh.points[mesh.cells]-mesh.points[0]
                vol=math.fsum(float(x) for x in np.einsum("ij,ij->i",p[:,0],np.cross(p[:,1],p[:,2]))/6)
                if math.isfinite(vol):surface_orientation["signed_enclosed_volume"]=vol
                if topo["components"]==1:surface_orientation["outward"]=vol>0 if math.isfinite(vol) and vol!=0 else None
        return {"status":status,"issues":issues,"uncertified_cells":uncertified,"topology":topo,"quality":report,
                "group_audit":group_audit,"surface_orientation":surface_orientation,"intersection_scope":scope,"solver_ready":False,
                "mesh_hash":mesh.digest}
    except MeshError as exc:
        return {"status":exc.status,"diagnostics":[str(exc)],"mesh_hash":mesh.digest,"solver_ready":False}

class ValidationReport(dict):
    @property
    def status(self):return self["status"]

def validate(mesh):return ValidationReport(_validate(mesh))
