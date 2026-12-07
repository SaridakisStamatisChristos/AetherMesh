"""Cell-specific metrics; sampling never implies warped-element certification."""
from itertools import combinations, product
from fractions import Fraction
import math
import numpy as np
from .contracts import require
from .topology import EDGES, FACETS, cell_measures

REF={"quad4":np.array([[0,0],[1,0],[1,1],[0,1]]),
     "hex8":np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]])}

def normalized_points(p):
    with np.errstate(over="ignore",invalid="ignore"):
        d=p-p[0]
    require(np.isfinite(d).all(),"unrepresentable local differences","numerical_failure")
    scale=float(np.max(np.abs(d)))
    return d/scale if scale else d

def affine(p,kind):
    # Exact binary64 affine relation, not a closeness test.
    ref=REF[kind];d=ref.shape[1]
    if p.shape[1]!=d: return False
    q=[[Fraction(float(x)) for x in row] for row in p]
    origin=q[0];axes=[q[next(i for i,v in enumerate(ref) if tuple(v)==tuple(int(j==k) for j in range(d)))] for k in range(d)]
    return all(q[i][j]==origin[j]+sum(int(ref[i,k])*(axes[k][j]-origin[j]) for k in range(d)) for i in range(len(q)) for j in range(d))

def jacobian_samples(p,kind):
    ref=REF[kind];d=ref.shape[1];require(p.shape[1]==d,"unsupported embedded tensor cell","unsupported")
    q=normalized_points(p)
    sample=[*product((0.,1.),repeat=d),*product(((1-1/math.sqrt(3))/2,(1+1/math.sqrt(3))/2),repeat=d),(0.5,)*d]
    values=[]
    for loc in sample:
        derivatives=np.array([[(1 if node[j] else -1)*math.prod(loc[k] if node[k] else 1-loc[k] for k in range(d) if k!=j) for j in range(d)] for node in ref])
        J=q.T@derivatives
        denominator=math.prod(float(np.linalg.norm(J[:,j])) for j in range(d))
        det=float(np.linalg.det(J))
        values.append(det/denominator if denominator else 0.0)
    return {"minimum_scaled_jacobian":min(values),"sample_count":len(values),"interior_certified":bool(affine(p,kind) and min(values)>0)}

def angle(a,b):
    na=float(np.linalg.norm(a));nb=float(np.linalg.norm(b))
    if not na or not nb:return None
    return math.degrees(math.acos(max(-1.,min(1.,float(np.dot(a,b)/(na*nb))))))

def quality(mesh):
    measures=cell_measures(mesh)
    rows=[]
    for idx,(p,m) in enumerate(zip(mesh.points[mesh.cells],measures)):
        q=normalized_points(p); kind=mesh.cell_type
        edge=[float(np.linalg.norm(q[i]-q[j])) for i,j in EDGES[kind]]
        total=sum(v*v for v in edge)
        row={"id":int(mesh.cell_ids[idx]),"measure":float(m),"edge_ratio":max(edge)/min(edge) if min(edge)>0 else None}
        if kind=="tri3":
            a=q[1]-q[0];b=q[2]-q[0]
            area=abs(float(a[0]*b[1]-a[1]*b[0]))/2 if q.shape[1]==2 else float(np.linalg.norm(np.cross(a,b)))/2
            val=4*math.sqrt(3)*area/total if total else 0.
            angles=[angle(q[(i+1)%3]-q[i],q[(i+2)%3]-q[i]) for i in range(3)]
            row.update(mean_ratio=min(1.,val) if val<=1+1e-14 else val,min_angle=min(angles) if None not in angles else None,max_angle=max(angles) if None not in angles else None)
        elif kind=="tet4":
            vol=abs(float(np.linalg.det((q[1:]-q[0]).T)))/6
            val=12*(3*vol)**(2/3)/total if total else 0.
            normals=[np.cross(q[j]-q[i],q[k]-q[i]) for i,j,k in FACETS[kind]]
            angles=[angle(normals[i],-normals[j]) for i,j in combinations(range(4),2)]
            row.update(mean_ratio=min(1.,val) if val<=1+1e-14 else val,min_dihedral=min(angles) if None not in angles else None,max_dihedral=max(angles) if None not in angles else None)
        elif kind in REF:
            row.update(jacobian_samples(p,kind))
        else:
            row["normalized_length_quality"]=1. if m>0 else 0.
        row["invalid"]=bool(m<=0 or min(edge)==0 or row.get("minimum_scaled_jacobian",1)<=0)
        rows.append(row)
    metric="mean_ratio" if mesh.cell_type in ("tri3","tet4") else "minimum_scaled_jacobian" if mesh.cell_type in REF else "normalized_length_quality"
    def stats(sub):
        vals=[r[metric] for r in sub]
        if not vals:return {"count":0,"min":None,"max":None,"mean":None,"histogram":None}
        counts,edges=np.histogram(vals,bins=10,range=(-1,1))
        return {"count":len(vals),"min":min(vals),"max":max(vals),"mean":math.fsum(vals)/len(vals),"histogram":{"counts":counts.tolist(),"edges":edges.tolist()}}
    lookup={r["id"]:r for r in rows}
    return {"metric":metric,"unit":mesh.unit,"measure_dimension":mesh.dimension,"rows":rows,"aggregate":stats(rows),
            "regions":{g.id:stats([lookup[i] for i in g.members]) for g in mesh.groups if g.dimension==mesh.dimension}}
