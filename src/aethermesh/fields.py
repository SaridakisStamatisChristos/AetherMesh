"""Neutral group manifests and explicit physical-unit conversions."""
from dataclasses import replace
import math
from .contracts import require, MeshError
from .topology import facet_measures, cell_measures

SCALE={"m":1.,"cm":.01,"mm":.001,"um":1e-6,"km":1000.,"in":.0254,"ft":.3048}

def boundary_manifest(mesh):
    cell={int(i):float(v) for i,v in zip(mesh.cell_ids,cell_measures(mesh))}
    facets=facet_measures(mesh,{k for g in mesh.groups if g.dimension==mesh.dimension-1 and g.dimension>0 for k in g.members})
    result=[]
    for g in mesh.groups:
        if g.dimension==mesh.dimension:measure=math.fsum(cell[i] for i in g.members)
        elif g.dimension==0:measure=float(len(g.members))
        elif g.dimension==mesh.dimension-1:measure=math.fsum(facets[k] for k in g.members)
        else:raise MeshError("unsupported group measure","unsupported")
        result.append({"id":g.id,"name":g.name,"dimension":g.dimension,"members":g.members,
                       "measure":measure,"measure_unit":mesh.unit+"^"+str(g.dimension) if g.dimension else "1"})
    return {"schema":1,"mesh_hash":mesh.digest,"coordinate_frame":mesh.frame,"length_unit":mesh.unit,"groups":result}

def convert_units(mesh,target):
    require(target in SCALE,"unsupported length unit")
    if target==mesh.unit:return mesh
    require(not mesh.fields,"unit conversion with field units requires explicit field conversion","unsupported")
    factor=SCALE[mesh.unit]/SCALE[target]
    return replace(mesh,points=mesh.points*factor,unit=target)
