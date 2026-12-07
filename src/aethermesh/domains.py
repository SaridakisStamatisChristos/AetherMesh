"""Bounded typed domain plans; JSON is data, never executable expressions."""
from dataclasses import dataclass
import math
from contextvars import ContextVar
from contextlib import contextmanager
from .contracts import require, UNITS, int_value, MAX_POINTS, MAX_CELLS

def real(x):
    require(type(x) in (float,int) and math.isfinite(x),"expected finite real")
    return float(x)

def count(x):
    require(int_value(x) and 1<=x<=MAX_CELLS,"invalid resolution")
    return int(x)

_limits=ContextVar("mesh_operation_limits",default=(MAX_POINTS,MAX_CELLS))
@contextmanager
def operation_limits(points,cells):
    old=_limits.get()
    token=_limits.set((min(old[0],points),min(old[1],cells)))
    try:yield
    finally:_limits.reset(token)
def limits():return _limits.get()
def budget(points,cells):
    p,c=limits()
    require(0<points<=p and 0<cells<=c,"mesh budget exceeded","resource_limit")

@dataclass(frozen=True)
class DomainSpec:
    kind: str
    parameters: dict
    unit: str="m"
    cell_type: str="tri3"
    def __post_init__(self):
        require(self.kind in ("line","rectangle","box","polygon","convex","extrusion"),"unsupported domain","unsupported")
        require(isinstance(self.parameters,dict) and self.unit in UNITS,"invalid domain parameters/units")
        required,optional={
            "line":({"length","n"},{"origin","spacing"}),
            "rectangle":({"width","height","nx","ny"},{"origin","x_spacing","y_spacing"}),
            "box":({"width","height","depth","nx","ny","nz"},{"origin"}),
            "polygon":({"outer"},{"holes","max_edge"}),
            "convex":({"points"},set()),
            "extrusion":({"base","height"},set())
        }[self.kind]
        keys=set(self.parameters)
        require(required<=keys,"missing domain parameters")
        require(keys<=required|optional,"unsupported domain parameters: "+", ".join(sorted(keys-required-optional)),"unsupported")
    @classmethod
    def line(cls,length,n,unit="m",origin=0,spacing=None):
        return cls("line",dict(length=length,n=n,origin=origin,spacing=spacing),unit,"line2")
    @classmethod
    def rectangle(cls,width,height,nx,ny,cell_type="tri3",unit="m",origin=(0,0),x_spacing=None,y_spacing=None):
        return cls("rectangle",dict(width=width,height=height,nx=nx,ny=ny,origin=origin,x_spacing=x_spacing,y_spacing=y_spacing),unit,cell_type)
    @classmethod
    def box(cls,width,height,depth,nx,ny,nz,cell_type="tet4",unit="m",origin=(0,0,0)):
        return cls("box",dict(width=width,height=height,depth=depth,nx=nx,ny=ny,nz=nz,origin=origin),unit,cell_type)
    @classmethod
    def polygon(cls,outer,holes=(),unit="m"):
        return cls("polygon",dict(outer=outer,holes=holes),unit,"tri3")
    @classmethod
    def convex(cls,points,unit="m"):
        require(len(points)>0,"empty point set")
        return cls("convex",dict(points=points),unit,"tri3" if len(points[0])==2 else "tet4")
    @classmethod
    def extrusion(cls,base,height):
        return cls("extrusion",dict(base=base.to_dict(),height=height),base.unit,"tet4")
