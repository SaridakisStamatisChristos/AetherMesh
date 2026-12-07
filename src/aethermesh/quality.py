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

def _divide(a,b):
    return np.divide(a,b,out=np.zeros_like(a,dtype=float),where=b!=0)

def _angles(a,b):
    denom=np.linalg.norm(a,axis=-1)*np.linalg.norm(b,axis=-1)
    val=np.degrees(np.arccos(np.clip(_divide(np.sum(a*b,axis=-1),denom),-1,1)))
    return np.where(denom>0,val,np.nan)

def quality(mesh):
    measures=cell_measures(mesh);kind=mesh.cell_type;p=mesh.points[mesh.cells]
    with np.errstate(over="ignore",invalid="ignore"):
        q=p-p[:,:1]
    require(np.isfinite(q).all(),"unrepresentable local differences","numerical_failure")
    scale=np.max(np.abs(q),axis=(1,2))
    q=np.divide(q,scale[:,None,None],out=np.zeros_like(q),where=scale[:,None,None]>0)
    edge=np.stack([np.linalg.norm(q[:,i]-q[:,j],axis=1) for i,j in EDGES[kind]],axis=1)
    emin=edge.min(axis=1);emax=edge.max(axis=1);total=np.sum(edge**2,axis=1)
    values={};cert=None
    if kind=="tri3":
        a,b=q[:,1],q[:,2]
        area=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])/2 if q.shape[2]==2 else np.linalg.norm(np.cross(a,b),axis=1)/2
        values["mean_ratio"]=_divide(4*math.sqrt(3)*area,total)
        angles=np.stack([_angles(q[:,(i+1)%3]-q[:,i],q[:,(i+2)%3]-q[:,i]) for i in range(3)],axis=1)
        values.update(min_angle=angles.min(axis=1),max_angle=angles.max(axis=1))
    elif kind=="tet4":
        vol=np.abs(np.linalg.det(q[:,1:]))/6
        values["mean_ratio"]=_divide(12*(3*vol)**(2/3),total)
        normals=[np.cross(q[:,j]-q[:,i],q[:,k]-q[:,i]) for i,j,k in FACETS[kind]]
        angles=np.stack([_angles(normals[i],-normals[j]) for i,j in combinations(range(4),2)],axis=1)
        values.update(min_dihedral=angles.min(axis=1),max_dihedral=angles.max(axis=1))
    elif kind in REF:
        ref=REF[kind];d=ref.shape[1];require(p.shape[2]==d,"unsupported embedded tensor cell","unsupported")
        sample=[*product((0.,1.),repeat=d),*product(((1-1/math.sqrt(3))/2,(1+1/math.sqrt(3))/2),repeat=d),(0.5,)*d]
        mins=np.full(len(p),np.inf)
        for loc in sample:
            derivatives=np.array([[(1 if node[j] else -1)*math.prod(loc[k] if node[k] else 1-loc[k] for k in range(d) if k!=j) for j in range(d)] for node in ref])
            J=q.transpose(0,2,1)@derivatives
            mins=np.minimum(mins,_divide(np.linalg.det(J),np.prod(np.linalg.norm(J,axis=1),axis=1)))
        values["minimum_scaled_jacobian"]=mins
        # Exact equality of each Cartesian coordinate to one of the corresponding axis endpoints
        # proves affine separability for structured cells. All others use the dyadic oracle.
        axes=[next(i for i,v in enumerate(ref) if tuple(v)==tuple(int(j==k) for j in range(d))) for k in range(d)]
        fast=np.ones(len(p),dtype=bool)
        for j in range(d):
            expected=np.where(ref[:,j][None,:],p[:,axes[j],j,None],p[:,0,j,None])
            fast&=np.all(p[:,:,j]==expected,axis=1)
        cert=fast.copy()
        for i in np.flatnonzero(~fast):cert[i]=affine(p[i],kind)
        cert&=mins>0
    else:values["normalized_length_quality"]=(measures>0).astype(float)
    if "mean_ratio" in values:
        v=values["mean_ratio"];values["mean_ratio"]=np.where(v<=1+1e-14,np.minimum(1,v),v)
    invalid=(measures<=0)|(emin==0)
    if "minimum_scaled_jacobian" in values:invalid|=values["minimum_scaled_jacobian"]<=0
    rows=[]
    for i,cid in enumerate(mesh.cell_ids):
        r={"id":int(cid),"measure":float(measures[i]),"edge_ratio":float(emax[i]/emin[i]) if emin[i]>0 else None,"invalid":bool(invalid[i])}
        for key,v in values.items():r[key]=float(v[i]) if np.isfinite(v[i]) else None
        if cert is not None:r.update(sample_count=len(sample),interior_certified=bool(cert[i]))
        rows.append(r)
    metric="mean_ratio" if kind in ("tri3","tet4") else "minimum_scaled_jacobian" if kind in REF else "normalized_length_quality"
    def stats(sub):
        vals=[r[metric] for r in sub]
        if not vals:return {"count":0,"min":None,"max":None,"mean":None,"histogram":None}
        counts,edges=np.histogram(vals,bins=10,range=(-1,1))
        return {"count":len(vals),"min":min(vals),"max":max(vals),"mean":math.fsum(vals)/len(vals),"histogram":{"counts":counts.tolist(),"edges":edges.tolist()}}
    lookup={r["id"]:r for r in rows}
    return {"metric":metric,"unit":mesh.unit,"measure_dimension":mesh.dimension,"rows":rows,"aggregate":stats(rows),
            "regions":{g.id:stats([lookup[i] for i in g.members]) for g in mesh.groups if g.dimension==mesh.dimension}}
