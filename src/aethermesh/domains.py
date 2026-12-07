"""Bounded typed domain plans; JSON is data, never executable expressions."""
from dataclasses import dataclass
import math
from .contracts import require, UNITS, int_value, MAX_POINTS, MAX_CELLS

def real(x):
    require(type(x) in (float,int) and math.isfinite(x),"expected finite real")
    return float(x)

def count(x):
    require(int_value(x) and 1<=x<=MAX_CELLS,"invalid resolution")
    return int(x)

def budget(points,cells):
    require(0<points<=MAX_POINTS and 0<cells<=MAX_CELLS,"mesh budget exceeded","resource_limit")

@dataclass(frozen=True)
class DomainSpec:
    kind: str
    parameters: dict
    unit: str="m"
    cell_type: str="tri3"
    def __post_init__(self):
        require(self.kind in ("line","rectangle","box","polygon","convex","extrusion"),"unsupported domain","unsupported")
        require(isinstance(self.parameters,dict) and self.unit in UNITS,"invalid domain parameters/units")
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
