"""Editable examples with explicit expected outcomes; failures are scientific fixtures."""
from dataclasses import replace
from .contracts import Mesh, Field, MeshError, require
import base64
from .domains import DomainSpec
from .generate import generate
from .operations import OperationPlan, execute

def _domain(spec):
    return {"operation":"generate","parameters":{"kind":spec.kind,"parameters":spec.parameters,"unit":spec.unit,"cell_type":spec.cell_type}}

def examples():
    p=DomainSpec.polygon([[0,0],[4,0],[4,4],[0,4]],[[[1,1],[1,3],[3,3],[3,1]]])
    entries=[
        ("line",DomainSpec.line(2,4),[], "ok"),
        ("line-offset",DomainSpec.line(2,4,origin=3,spacing=[0,.25,.5,1,2]),[],"ok"),
        ("rectangle-tri",DomainSpec.rectangle(2,1,12,6),[],"ok"),
        ("rectangle-quad",DomainSpec.rectangle(2,1,8,4,"quad4"),[],"ok"),
        ("rectangle-offset",DomainSpec.rectangle(2,1,3,2,origin=(-2,4)),[],"ok"),
        ("annulus",p,[],"ok"),
        ("concave-l",DomainSpec.polygon([[0,0],[3,0],[3,1],[1,1],[1,3],[0,3]]),[],"ok"),
        ("cube-tet",DomainSpec.box(1,1,1,2,2,2),[],"ok"),
        ("cube-hex",DomainSpec.box(1,1,1,2,2,2,"hex8"),[],"ok"),
        ("convex-2d",DomainSpec.convex([[0,0],[2,0],[0,2],[.4,.4]]),[],"ok"),
        ("convex-3d",DomainSpec.convex([[0,0,0],[1,0,0],[0,1,0],[0,0,1],[.1,.1,.1]]),[],"ok"),
        ("triangle-refine",DomainSpec.rectangle(1,1,2,2),[{"operation":"refine","parameters":{"levels":1}}],"ok"),
        ("triangle-marked",DomainSpec.rectangle(1,1,2,2),[{"operation":"refine","parameters":{"strategy":"marked","marked":[0]}}],"ok"),
        ("tetra-refine",DomainSpec.box(1,1,1,1,1,1),[{"operation":"refine","parameters":{}}],"ok"),
        ("quality",DomainSpec.rectangle(2,1,4,2),[{"operation":"quality","parameters":{}}],"ok"),
        ("boundary-manifest",p,[{"operation":"boundary","parameters":{}}],"ok"),
        ("slice-cube",DomainSpec.box(1,1,1,1,1,1),[{"operation":"slice","parameters":{"axis":"z","value":.5}}],"ok"),
        ("unit-conversion",DomainSpec.rectangle(1,1,2,2),[{"operation":"convert_units","parameters":{"target":"cm"}}],"ok"),
        ("invalid-polygon",DomainSpec.polygon([[0,0],[1,1],[0,1],[1,0]]),[],"invalid_input"),
        ("invalid-resolution",DomainSpec.rectangle(1,1,0,3),[],"invalid_input"),
        ("invalid-convex",DomainSpec.convex([[0,0],[1,0],[2,0]]),[],"numerical_failure")]
    result={name:{"steps":[_domain(spec),*ops],"expected":expected} for name,spec,ops,expected in entries}
    result["extruded-annulus"]={"steps":[_domain(p),{"operation":"extrude-current","parameters":{"height":2}}],"expected":"ok"}
    result["field-conservation"]={"steps":[_domain(DomainSpec.rectangle(1,1,1,1)),{"operation":"metadata","parameters":{"fields":[{"name":"amount","association":"cell","values":[4,8],"unit":"kg","semantics":"extensive","mask":None,"interpolation":"measure"}]}},{"operation":"refine","parameters":{}}],"expected":"ok"}
    result["repair-noop-preview"]={"steps":[_domain(DomainSpec.rectangle(1,1,1,1)),{"operation":"repair_preview","parameters":{"duplicates":True,"orphans":True,"orient":True}}],"expected":"ok"}
    result["smoothing"]={"steps":[_domain(DomainSpec.rectangle(1,1,2,2)),{"operation":"smooth","parameters":{"max_displacement":0.1}}],"expected":"ok"}
    result["surface-stl"]={"steps":[_domain(DomainSpec.box(1,1,1,1,1,1)),{"operation":"extract_surface","parameters":{}},{"operation":"exchange_roundtrip","parameters":{"format":"stl"}}],"expected":"ok","analytic":{"area":6,"cells":12}}
    for fmt in ("canonical","vtu","gmsh22","gmsh41"):
        result["exchange-"+fmt]={"steps":[_domain(DomainSpec.rectangle(2,1,3,2)),{"operation":"exchange_roundtrip","parameters":{"format":fmt}}],"expected":"ok","analytic":{"area":2,"cells":12}}
    result["affine-study"]={"steps":[_domain(DomainSpec.rectangle(1,1,1,1)),{"operation":"metadata","parameters":{"fields":[{"name":"f","association":"point","values":[1,3,-2,0],"unit":"1","semantics":"intensive","mask":None,"interpolation":"linear"}]}},{"operation":"refine","parameters":{}},{"operation":"study","parameters":{"field_name":"f","coefficients":[2,-3],"intercept":1}}],"expected":"ok","analytic":{"max_abs_error":0}}
    result["comparison-identical"]={"steps":[_domain(DomainSpec.line(2,4)),{"operation":"compare-current","parameters":{}}],"expected":"ok","analytic":{"measure_delta":0}}
    result["invalid-overlap"]={"steps":[{"operation":"import","parameters":{"format":"canonical","raw":base64.b64encode(Mesh([[0,0],[2,0],[0,2],[.5,.5],[1,.5],[.5,1]],[[0,1,2],[3,4,5]],"tri3").encode()).decode()}}],"expected":"topology_failure"}
    return result

def run_example(name,definition=None,cancel=None):
    entry=definition if definition is not None else examples().get(name)
    require(isinstance(entry,dict) and set(entry)<={"steps","expected","analytic"} and isinstance(entry.get("steps"),list) and 1<=len(entry["steps"])<=20 and isinstance(entry.get("expected"),str),"invalid gallery definition")
    mesh=None;steps=[];status="ok"
    for step in entry["steps"]:
        if cancel and cancel():raise MeshError("cancelled","cancelled")
        op=step["operation"];p=step["parameters"]
        require(op not in ("gallery",),"nested galleries unsupported","unsupported")
        if op=="compare-current":op="compare";p={"other":mesh.to_dict()}
        if op=="extrude-current":
            spec=DomainSpec.extrusion(mesh,p["height"]);step=_domain(spec);op=step["operation"];p=step["parameters"];mesh=None
        r=execute(OperationPlan(op,mesh.digest if mesh is not None else None,p),mesh,cancel=cancel)
        steps.append(r.to_dict());status=r.status
        if r.status in ("cancelled","resource_limit"):raise MeshError("gallery operation stopped",r.status)
        if r.status!="ok":break
        if r.mesh is not None:mesh=r.mesh
    require(status==entry["expected"],"gallery result differs from expected: "+status,"quality_rejected")
    return {"mesh":mesh if status=="ok" else None,"steps":steps,"expected":entry["expected"]}
