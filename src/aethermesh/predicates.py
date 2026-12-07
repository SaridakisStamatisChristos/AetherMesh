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
