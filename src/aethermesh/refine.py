"""Conforming simplex refinement with stable midpoint identity and field lineage."""
from dataclasses import dataclass, replace
from itertools import combinations
import math
import numpy as np
from .contracts import Mesh, Group, Field, MeshError, require, facet_keys, int_value
from .domains import budget, limits
from .topology import cell_measures
from .predicates import orientation
from .validate import validate

@dataclass(frozen=True)
class Refinement:
    mesh: Mesh
    parents: dict
    midpoint_parents: dict
    facet_children: dict
    warnings: tuple = ()

def edge(a,b):
    return tuple(sorted((int(a),int(b))))

def tri_children(row,mid):
    a,b,c=map(int,row)
    marks=[edge(a,b) in mid,edge(b,c) in mid,edge(c,a) in mid]
    n=sum(marks)
    if n==0:return [(a,b,c)]
    if n==3:
        u,v,w=mid[edge(a,b)],mid[edge(b,c)],mid[edge(c,a)]
        return [(a,u,w),(u,b,v),(w,v,c),(u,v,w)]
    for _ in range(3):
        ab,bc,ca=edge(a,b),edge(b,c),edge(c,a)
        if n==1 and ab in mid:
            u=mid[ab];return [(a,u,c),(u,b,c)]
        if n==2 and ab in mid and bc in mid:
            u,v=mid[ab],mid[bc]
            return [(u,b,v),(a,u,c),(u,v,c)]
        a,b,c=b,c,a
    raise MeshError("invalid edge split pattern","topology_failure")

def tet_children(row,mid):
    a,b,c,d=map(int,row)
    e={edge(i,j):mid[edge(i,j)] for i,j in combinations(row,2)}
    ab,ac,ad,bc,bd,cd=(e[edge(i,j)] for i,j in ((a,b),(a,c),(a,d),(b,c),(b,d),(c,d)))
    children=[(a,ab,ac,ad),(b,ab,bc,bd),(c,ac,bc,cd),(d,ad,bd,cd)]
    options=[((ab,cd),(ac,ad,bd,bc)),((ac,bd),(ab,ad,cd,bc)),((ad,bc),(ab,ac,cd,bd))]
    (u,v),ring=min(options,key=lambda item:edge(*item[0]))
    children.extend((u,v,ring[i],ring[(i+1)%4]) for i in range(4))
    return children

def weighted(value,w):
    if isinstance(value,tuple):return tuple(float(v)*w for v in value)
    return float(value)*w

def interpolate(a,b):
    if isinstance(a,tuple):return tuple(float(x)*.5+float(y)*.5 for x,y in zip(a,b))
    return float(a)*.5+float(b)*.5

def transfer_fields(old,new,midpoint_parents,parents,facet_children):
    old_point={int(x):j for j,x in enumerate(old.point_ids)}
    old_cell={int(x):j for j,x in enumerate(old.cell_ids)}
    old_measures=cell_measures(old);new_measures=cell_measures(new)
    old_facets=sorted(facet_keys(old.cell_type,old.point_ids[old.cells]))
    new_facets=sorted(facet_keys(new.cell_type,new.point_ids[new.cells]))
    old_facet_index={k:j for j,k in enumerate(old_facets)}
    facet_parent={child:k for k,children in facet_children.items() for child in children}
    fields=[];warnings=[]
    for f in old.fields:
        vals=[];masks=[]
        def value(j):
            return f.values[j],True if f.mask is None else f.mask[j]
        if f.association=="point":
            for i0 in new.point_ids:
                i=int(i0)
                if i in old_point:v,ok=value(old_point[i])
                else:
                    a,b=midpoint_parents[i];v1,m1=value(old_point[a]);v2,m2=value(old_point[b]);ok=m1 and m2
                    if f.semantics=="intensive" and f.interpolation=="linear":v=interpolate(v1,v2)
                    elif f.semantics=="categorical" and v1==v2:v=v1
                    else:raise MeshError("unsupported midpoint field policy: "+f.name,"unsupported")
                vals.append(v);masks.append(ok)
        elif f.association=="cell":
            for j,i0 in enumerate(new.cell_ids):
                parent=parents[int(i0)];idx=old_cell[parent];v,ok=value(idx)
                if f.semantics=="extensive" and f.interpolation=="measure":
                    v=weighted(v,float(new_measures[j]/old_measures[idx]))
                elif f.semantics not in ("intensive","categorical") or f.interpolation not in ("constant","none"):
                    raise MeshError("unsupported cell field policy: "+f.name,"unsupported")
                vals.append(v);masks.append(ok)
        else:
            from .topology import facet_measures
            old_fm=facet_measures(old);new_fm=facet_measures(new)
            for key in new_facets:
                if key not in facet_parent:
                    v=f.values[0]
                    vals.append(tuple(0 if not isinstance(x,str) else "" for x in v) if isinstance(v,tuple) else "" if isinstance(v,str) else 0)
                    masks.append(False);continue
                parent=facet_parent[key];v,ok=value(old_facet_index[parent])
                if f.semantics=="extensive" and f.interpolation=="measure":
                    v=weighted(v,new_fm[key]/old_fm[parent])
                elif f.semantics not in ("intensive","categorical") or f.interpolation not in ("constant","none"):
                    raise MeshError("unsupported facet field policy: "+f.name,"unsupported")
                vals.append(v);masks.append(ok)
            if any(k not in facet_parent for k in new_facets):warnings.append("New interior facets have invalid mask for "+f.name)
        fields.append(replace(f,values=tuple(vals),mask=tuple(masks) if f.mask is not None or not all(masks) else None))
    return tuple(fields),tuple(warnings)

def _once(mesh,strategy,marked,cancel):
    require(mesh.cell_type in ("tri3","tet4"),"refinement supports homogeneous simplices only","unsupported")
    report=validate(mesh);require(report["status"]=="ok","input mesh fails validation","topology_failure")
    is_tet=mesh.cell_type=="tet4"
    require(strategy in ("uniform","marked") and (not is_tet or strategy=="uniform"),"unsupported refinement strategy","unsupported")
    ids=set(map(int,mesh.cell_ids))
    if strategy=="marked":
        require(marked is not None and all(int_value(v) for v in marked),"invalid marked cells")
        selected=set(marked);require(bool(selected) and selected<=ids,"unknown/empty marked cells")
    else:
        require(marked is None,"marked IDs supplied to uniform refinement")
        selected=ids
    split=sorted({edge(a,b) for i,row in zip(mesh.cell_ids,mesh.point_ids[mesh.cells]) if int(i) in selected for a,b in combinations(row,2)})
    # Each marked triangle with k split edges produces k+1 children.
    split_set=set(split)
    output_cells=len(mesh.cells)*8 if is_tet else sum(1+sum(edge(a,b) in split_set for a,b in combinations(row,2)) for row in mesh.point_ids[mesh.cells])
    budget(len(mesh.points)+len(split),output_cells)
    require(max(map(int,mesh.point_ids))+len(split)<=2**63-1,"point ID exhaustion","resource_limit")
    require(max(map(int,mesh.cell_ids))+len(mesh.cells)*(8 if is_tet else 4)<=2**63-1,"cell ID exhaustion","resource_limit")
    lookup={int(i):j for j,i in enumerate(mesh.point_ids)}
    point_ids=list(map(int,mesh.point_ids));points=mesh.points.tolist()
    mid={};midpoint_parents={}
    for k,(a,b) in enumerate(split):
        if cancel and k%1024==0 and cancel():raise MeshError("cancelled","cancelled")
        pa,pb=mesh.points[lookup[a]],mesh.points[lookup[b]]
        p=pa*.5+pb*.5
        require(np.isfinite(p).all() and not np.array_equal(p,pa) and not np.array_equal(p,pb),"midpoint rounded to endpoint","numerical_failure")
        j=point_ids[-1]+1 if len(point_ids)>len(mesh.points) else max(point_ids)+1
        mid[(a,b)]=j;midpoint_parents[j]=(a,b);point_ids.append(j);points.append(p.tolist());lookup[j]=len(points)-1
    cells=[];cell_ids=[];parents={};next_id=max(ids)+1
    pts=np.asarray(points)
    for k,(cid,row) in enumerate(zip(mesh.cell_ids,mesh.point_ids[mesh.cells])):
        if cancel and k%1024==0 and cancel():raise MeshError("cancelled","cancelled")
        children=tet_children(row,mid) if is_tet else tri_children(row,mid)
        for child in children:
            indices=[lookup[i] for i in child]
            if is_tet:
                sign=orientation(pts[indices]);require(sign!=0,"degenerate child","topology_failure")
                if sign<0:indices[-1],indices[-2]=indices[-2],indices[-1]
            child_id=int(cid) if len(children)==1 else next_id
            if len(children)!=1:next_id+=1
            cells.append(indices);cell_ids.append(child_id);parents[child_id]=int(cid)
    new=Mesh(pts,cells,mesh.cell_type,mesh.unit,mesh.frame,point_ids,cell_ids)
    old_facets=facet_keys(mesh.cell_type,mesh.point_ids[mesh.cells]);new_facets=facet_keys(new.cell_type,new.point_ids[new.cells])
    facet_children={}
    for f in sorted(old_facets):
        if is_tet:children=tri_children(f,mid)
        elif f in mid:children=[(f[0],mid[f]),(mid[f],f[1])]
        else:children=[f]
        keys=tuple(sorted(tuple(sorted(c)) for c in children))
        require(set(keys)<=new_facets,"facet split missing","topology_failure")
        facet_children[f]=keys
    child_ids={}
    for child,parent in parents.items():child_ids.setdefault(parent,[]).append(child)
    groups=[]
    for g in mesh.groups:
        if g.dimension==mesh.dimension:members=tuple(c for p in g.members for c in child_ids[p])
        elif g.dimension==mesh.dimension-1:members=tuple(c for p in g.members for c in facet_children[p])
        elif g.dimension==0:members=g.members
        else:raise MeshError("unsupported group refinement","unsupported")
        groups.append(replace(g,members=members))
    new=replace(new,groups=tuple(groups))
    fields,warnings=transfer_fields(mesh,new,midpoint_parents,parents,facet_children)
    new=replace(new,fields=fields)
    report=validate(new);require(report["status"]=="ok","refined mesh fails validation","topology_failure")
    old_m=cell_measures(mesh);new_m=cell_measures(new);sums={}
    for i,m in zip(new.cell_ids,new_m):sums.setdefault(parents[int(i)],[]).append(float(m))
    for i,m in zip(mesh.cell_ids,old_m):
        require(math.isclose(math.fsum(sums[int(i)]),float(m),rel_tol=1e-10,abs_tol=0),"parent measure not conserved","numerical_failure")
    return Refinement(new,parents,midpoint_parents,facet_children,warnings)

def refine(mesh,strategy="uniform",levels=1,marked=None,cancel=None):
    require(int_value(levels) and 1<=levels<=10,"invalid refinement levels")
    require(strategy!="marked" or levels==1,"multilevel marked refinement requires explicit new marks","unsupported")
    if strategy=="uniform":
        factor=8 if mesh.cell_type=="tet4" else 4
        require(len(mesh.cells)*factor**levels<=limits()[1],"multilevel cell budget exceeded","resource_limit")
    result=_once(mesh,strategy,marked,cancel)
    for _ in range(1,levels):
        nxt=_once(result.mesh,strategy,None,cancel)
        # Parent lineage composes back to original input; midpoint lineage retains immediate edges.
        result=Refinement(nxt.mesh,{k:result.parents[v] for k,v in nxt.parents.items()},
                          {**result.midpoint_parents,**nxt.midpoint_parents},
                          {k:tuple(c for child in v for c in nxt.facet_children[child]) for k,v in result.facet_children.items()},
                          result.warnings+nxt.warnings)
    return result
