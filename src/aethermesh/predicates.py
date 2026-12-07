"""Exact signs for binary64 simplex orientation; finite physical measure separately."""
from fractions import Fraction
from itertools import permutations
import math
import numpy as np
from .contracts import require

def _parity(p):
    return -1 if sum(p[i]>p[j] for i in range(len(p)) for j in range(i+1,len(p)))%2 else 1

def exact_det(points):
    d=len(points)-1
    require(d in (2,3) and np.shape(points)==(d+1,d),"invalid simplex")
    a=[[Fraction(float(points[i+1][j]))-Fraction(float(points[0][j])) for j in range(d)] for i in range(d)]
    return sum((_parity(p)*math.prod(a[i][p[i]] for i in range(d)) for p in permutations(range(d))),Fraction(0))

def orientation(points):
    """No epsilon-based sign. Exact dyadic arithmetic covers cancellation and subnormals."""
    det=exact_det(points)
    return (det>0)-(det<0)

def simplex_measure(points):
    points=np.asarray(points,dtype=float)
    d=len(points)-1
    if points.shape==(d+1,d) and d in (2,3):
        value=exact_det(points)/math.factorial(d)
        try:
            result=float(value)
        except OverflowError:
            require(False,"unrepresentable physical measure","numerical_failure")
        require(math.isfinite(result) and (result!=0 or value==0),"unrepresentable physical measure","numerical_failure")
        return result
    with np.errstate(over="ignore",invalid="ignore"):
        delta=points[1:]-points[0]
    require(np.isfinite(delta).all(),"unrepresentable local differences","numerical_failure")
    if d==1:
        result=math.hypot(*delta[0])
    elif d==2 and points.shape==(3,3):
        # Exact components avoid underflow before the norm.
        a=[Fraction(float(x))-Fraction(float(y)) for x,y in zip(points[1],points[0])]
        b=[Fraction(float(x))-Fraction(float(y)) for x,y in zip(points[2],points[0])]
        cross=[(a[i]*b[j]-a[j]*b[i])/2 for i,j in ((1,2),(2,0),(0,1))]
        try: result=math.hypot(*(float(x) for x in cross))
        except OverflowError: require(False,"unrepresentable area","numerical_failure")
        require(result!=0 or not any(cross),"underflowed surface area","numerical_failure")
    else:
        require(False,"unsupported simplex embedding","unsupported")
    require(math.isfinite(result),"unrepresentable measure","numerical_failure")
    return result

def batch_simplex_measure(points):
    """Vector filter on moderate-scale local differences; exact dyadics otherwise.
    32u bounds the roundoff of the 2/3D signed determinant expansion (including
    subtraction); require |det| > 1e-4 permanent for relative accuracy, not just sign.
    Restrict nonzero differences to [1e-90,1e90] to avoid intermediate under/overflow.
    """
    p=np.asarray(points,dtype=float);d=p.shape[1]-1;embed=p.shape[2]
    with np.errstate(over="ignore",invalid="ignore",under="ignore"):
        q=p[:,1:]-p[:,:1]
        a=np.abs(q)
        safe=np.all(np.isfinite(q)&((a==0)|((a>=1e-90)&(a<=1e90))),axis=(1,2))
        if d==1:
            val=np.hypot.reduce(q[:,0],axis=1)
        elif d==embed and d in (2,3):
            terms=np.stack([_parity(s)*np.prod(q[:,range(d),s],axis=1) for s in permutations(range(d))],axis=1)
            det=terms.sum(axis=1);permanent=np.abs(terms).sum(axis=1)
            safe&=(np.abs(det)>1e-4*permanent)
            val=det/math.factorial(d)
        elif d==2 and embed==3:
            u,v=q[:,0],q[:,1];cross=np.cross(u,v)
            permanent=np.stack([np.abs(u[:,i]*v[:,j])+np.abs(u[:,j]*v[:,i]) for i,j in ((1,2),(2,0),(0,1))],axis=1)
            safe&=np.all((permanent==0)|(np.abs(cross)>1e-4*permanent),axis=1)
            val=np.hypot.reduce(cross,axis=1)/2
        else:require(False,"unsupported simplex embedding","unsupported")
        safe&=np.isfinite(val)
    for i in np.flatnonzero(~safe):val[i]=simplex_measure(p[i])
    return val
