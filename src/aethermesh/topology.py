"""Stable-ID incidence, orientation, adjacency and Euler diagnostics."""
from collections import defaultdict
from itertools import combinations
import numpy as np
from .contracts import FACETS, require
from .predicates import simplex_measure, batch_simplex_measure

EDGES={"line2":((0,1),),"tri3":((0,1),(1,2),(2,0)),
       "quad4":((0,1),(1,2),(2,3),(3,0)),
       "tet4":tuple(combinations(range(4),2)),
       "hex8":((0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7))}

def oriented_incidence(mesh):
    incidence=defaultdict(list)
    for index,row in enumerate(mesh.point_ids[mesh.cells]):
        for local,fac in enumerate(FACETS[mesh.cell_type]):
            ordered=tuple(int(row[i]) for i in fac)
            key=ordered[0] if mesh.dimension==1 else tuple(sorted(ordered))
            incidence[key].append((int(mesh.cell_ids[index]),ordered,local))
    return dict(incidence)

def opposite(a,b):
    if len(a)==2:
        return a==b[::-1]
    rev=b[::-1]
    return any(a==rev[i:]+rev[:i] for i in range(len(rev)))

def topology(mesh):
    incidence=oriented_incidence(mesh)
    parent={int(i):int(i) for i in mesh.cell_ids}
    def find(a):
        while parent[a]!=a:
            parent[a]=parent[parent[a]]; a=parent[a]
        return a
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b: parent[max(a,b)]=min(a,b)
    boundary=[]; interior=[]; nonmanifold=[]; conflicts=[]
    adjacency={int(i):[] for i in mesh.cell_ids}
    for key,entries in incidence.items():
        if len(entries)==1: boundary.append(key)
        elif len(entries)==2:
            interior.append(key)
            a,b=entries
            adjacency[a[0]].append(b[0]); adjacency[b[0]].append(a[0])
            if not (a[2]!=b[2] if mesh.dimension==1 else opposite(a[1],b[1])):
                conflicts.append(key)
        else: nonmanifold.append(key)
        for e in entries[1:]: union(entries[0][0],e[0])
    edges={tuple(sorted((int(r[i]),int(r[j])))) for r in mesh.point_ids[mesh.cells] for i,j in EDGES[mesh.cell_type]}
    used=set(map(int,mesh.point_ids[mesh.cells].flat))
    v,e,c=len(used),len(edges),len(mesh.cells)
    euler=v-e if mesh.dimension==1 else v-e+c if mesh.dimension==2 else v-e+len(incidence)-c
    return {"vertices":v,"edges":e,"cells":c,"facets":len(incidence),"euler":euler,
            "boundary":sorted(boundary),"interior":sorted(interior),"nonmanifold":sorted(nonmanifold),
            "orientation_conflicts":sorted(conflicts),"components":len({find(i) for i in parent}),
            "adjacency":{str(k):sorted(set(v)) for k,v in adjacency.items()},
            "isolated_points":sorted(set(map(int,mesh.point_ids))-used)}

def cell_measures(mesh):
    p=mesh.points[mesh.cells];kind=mesh.cell_type
    if kind in ("line2","tri3","tet4"):m=batch_simplex_measure(p)
    elif kind=="quad4":m=batch_simplex_measure(p[:,[0,1,2]])+batch_simplex_measure(p[:,[0,2,3]])
    elif kind=="hex8":m=sum(batch_simplex_measure(p[:,list(t)]) for t in ((0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6)))
    else:require(False,"unsupported cell type","unsupported")
    require(np.isfinite(m).all(),"nonfinite cell measure","numerical_failure")
    return m

def facet_measures(mesh,keys=None):
    if mesh.dimension==1:return {k:1.0 for k in (oriented_incidence(mesh) if keys is None else keys)}
    inc=oriented_incidence(mesh);ids={int(i):j for j,i in enumerate(mesh.point_ids)}
    keys=list(inc if keys is None else keys)
    if not keys:return {}
    p=mesh.points[np.array([[ids[i] for i in inc[k][0][1]] for k in keys])]
    vals=np.abs(batch_simplex_measure(p)) if p.shape[1]<=3 else np.abs(batch_simplex_measure(p[:,[0,1,2]]))+np.abs(batch_simplex_measure(p[:,[0,2,3]]))
    return dict(zip(keys,map(float,vals)))

def facet_measure(mesh,key):return facet_measures(mesh,[key])[key]
