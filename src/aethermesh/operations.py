"""Shared typed dispatch: SDK, CLI and workbench use identical scientific operations."""
from dataclasses import dataclass, field, replace
import hashlib
import base64
import binascii
from pathlib import Path
import tempfile
import time
from .registry import doctor
from .contracts import MAX_POINTS,MAX_CELLS
from .contracts import Mesh, Group, Field, MeshError, require, json_bytes, strict_json, MAX_BYTES
from .topology import topology, cell_measures

def _immutable(*args,**kwargs):raise TypeError("operation plan is immutable")
class _FrozenDict(dict):
    __setitem__=__delitem__=clear=pop=popitem=setdefault=update=__ior__=_immutable
class _FrozenList(list):
    __setitem__=__delitem__=append=clear=extend=insert=pop=remove=reverse=sort=__iadd__=__imul__=_immutable
def _freeze(value):
    if isinstance(value,dict):return _FrozenDict({k:_freeze(v) for k,v in value.items()})
    if isinstance(value,list):return _FrozenList(_freeze(v) for v in value)
    return value

@dataclass(frozen=True)
class OperationPlan:
    operation: str
    input_hash: str | None = None
    parameters: dict = field(default_factory=dict)
    version: int = 1
    expected_revision: str | None = None
    budgets: dict = field(default_factory=lambda:{"points":MAX_POINTS,"cells":MAX_CELLS,"bytes":MAX_BYTES})
    tolerance: dict = field(default_factory=lambda:{"relative":1e-10,"orientation":"exact-sign","physical_degeneracy":"zero measure"})
    seed: int | None = None
    def __post_init__(self):
        require(type(self.version) is int and self.version==1,"unsupported operation version","unsupported")
        require(isinstance(self.operation,str) and isinstance(self.parameters,dict),"invalid operation")
        require(self.input_hash is None or isinstance(self.input_hash,str) and len(self.input_hash)==64 and all(v in "0123456789abcdef" for v in self.input_hash),"invalid input digest")
        require(self.expected_revision is None or isinstance(self.expected_revision,str),"invalid revision")
        require(isinstance(self.budgets,dict) and set(self.budgets)=={"points","cells","bytes"} and all(type(v) is int and 0<v<=limit for v,limit in zip((self.budgets["points"],self.budgets["cells"],self.budgets["bytes"]),(MAX_POINTS,MAX_CELLS,MAX_BYTES))),"invalid operation budgets")
        require(self.tolerance=={"relative":1e-10,"orientation":"exact-sign","physical_degeneracy":"zero measure"},"unsupported tolerance policy","unsupported")
        require(self.seed is None or type(self.seed) is int,"invalid seed")
        object.__setattr__(self,"parameters",_freeze(strict_json(json_bytes(self.parameters))))
        object.__setattr__(self,"budgets",_freeze(dict(self.budgets)));object.__setattr__(self,"tolerance",_freeze(dict(self.tolerance)))
    def to_dict(self):
        return strict_json(json_bytes({"operation":self.operation,"input_hash":self.input_hash,"parameters":self.parameters,"version":self.version,"expected_revision":self.expected_revision,"budgets":self.budgets,"tolerance":self.tolerance,"seed":self.seed}))
    def signature(self):
        return hashlib.sha256(json_bytes(self.to_dict())).hexdigest()
    @property
    def backend(self):return "aethermesh-core-v1"
    @property
    def cancellation_policy(self):return "cooperative safe checkpoints; native library calls may be noninterruptible"
    def execution_contract(self):
        return {"backend":self.backend,"operation_version":self.version,"cancellation_policy":self.cancellation_policy,"tolerance":dict(self.tolerance)}

@dataclass(frozen=True)
class OperationResult:
    status: str
    signature: str
    diagnostics: tuple = ()
    metrics: dict = field(default_factory=dict)
    mesh: object = None
    execution: dict = field(default_factory=dict,compare=False)
    @property
    def output_hash(self):
        return self.mesh.digest if self.mesh is not None else hashlib.sha256(json_bytes(strict_json(json_bytes(self.metrics)))).hexdigest()
    def to_dict(self,include_mesh=False,include_execution=False):
        result={"status":self.status,"signature":self.signature,"diagnostics":self.diagnostics,"metrics":self.metrics,"output_hash":self.output_hash}
        if include_mesh and self.mesh is not None:result["mesh"]=self.mesh.to_dict()
        if include_execution:result["execution"]=strict_json(json_bytes(self.execution))
        return result

def _import(p,byte_limit=MAX_BYTES):
    from .exchange import read_mesh
    require(set(p)<={"raw","sidecar","format","unit","coordinate_dimension","stl_vertex_policy"},"unknown import parameters")
    fmt=p.get("format","canonical");suffix={"canonical":".mesh","vtu":".vtu","gmsh22":".msh","gmsh41":".msh","stl":".stl"}.get(fmt)
    require(suffix is not None,"unsupported format","unsupported")
    try:
        require(isinstance(p["raw"],str) and len(p["raw"])<=4*((byte_limit+2)//3),"import exceeds budget","resource_limit")
        data=base64.b64decode(p["raw"],validate=True)
        require(not p.get("sidecar") or isinstance(p["sidecar"],str) and len(p["sidecar"])<=4*((byte_limit+2)//3),"sidecar exceeds budget","resource_limit")
        side=base64.b64decode(p["sidecar"],validate=True) if p.get("sidecar") else None
    except (binascii.Error,TypeError) as exc:raise MeshError("invalid base64 import") from exc
    require(len(data)+(len(side) if side else 0)<=byte_limit,"import exceeds budget","resource_limit")
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/("input"+suffix);path.write_bytes(data)
        if side is not None:Path(str(path)+".aether.json").write_bytes(side)
        m=read_mesh(path,unit=p.get("unit"),fmt=fmt,coordinate_dimension=p.get("coordinate_dimension"),stl_vertex_policy=p.get("stl_vertex_policy","facet-local"))
    return m,{"raw_sha256":hashlib.sha256(data).hexdigest(),"sidecar_sha256":hashlib.sha256(side).hexdigest() if side else None}

def _execute(plan,mesh=None,cancel=None):
    signature=plan.signature()
    try:
        if cancel and cancel():raise MeshError("cancelled","cancelled")
        if mesh is not None:
            from .domains import budget
            budget(len(mesh.points),len(mesh.cells))
            require(plan.input_hash==mesh.digest,"input hash mismatch","conflict")
            require(len(mesh.points)<=plan.budgets["points"] and len(mesh.cells)<=plan.budgets["cells"] and len(mesh.encode())<=plan.budgets["bytes"],"input operation budget exceeded","resource_limit")
        else:require(plan.input_hash is None,"missing plan input","conflict")
        op=plan.operation;p=plan.parameters
        if op=="generate":
            from .domains import DomainSpec, estimate_resources
            from .generate import generate
            require(mesh is None,"generation takes domain parameters only")
            m=generate(DomainSpec(**p),cancel=cancel)
            return OperationResult("ok",signature,metrics={"points":len(m.points),"cells":len(m.cells),"measure":float(sum(cell_measures(m))),"resource_estimate":estimate_resources(len(m.points),len(m.cells)),"generation_scope":"structured templates, constrained polygon coverage, convex hull or prism partition"},mesh=m)
        if op=="import":
            from .validate import validate
            require(mesh is None,"import takes no mesh input")
            m,metrics=_import(p,plan.budgets["bytes"]);r=validate(m);metrics["validation"]=r
            if r["status"]!="ok":return OperationResult(r["status"],signature,("Imported mesh rejected; raw evidence retained",),metrics)
            return OperationResult("ok",signature,metrics=metrics,mesh=m)
        if op=="gallery":
            from .gallery import run_example
            require(mesh is None,"gallery takes no input mesh")
            require(set(p)<={"name","definition"},"unknown gallery parameters")
            result=run_example(p["name"],p.get("definition"),cancel=cancel)
            return OperationResult(result["expected"],signature,metrics={"steps":result["steps"],"expected":result["expected"]},mesh=result["mesh"])
        require(mesh is not None,"operation requires input mesh")
        if op=="topology":
            require(not p,"unexpected parameters")
            return OperationResult("ok",signature,metrics=topology(mesh))
        if op=="measure":
            require(not p,"unexpected parameters")
            return OperationResult("ok",signature,metrics={"measure":cell_measures(mesh).tolist()})
        if op=="validate":
            from .validate import validate
            require(not p,"unexpected parameters");r=validate(mesh)
            return OperationResult(r["status"],signature,metrics=r)
        if op=="quality":
            from .quality import quality
            require(not p,"unexpected parameters")
            return OperationResult("ok",signature,metrics=quality(mesh))
        if op=="refine":
            from .refine import refine
            r=refine(mesh,cancel=cancel,**p)
            metrics={"parents":r.parents,"midpoint_parents":r.midpoint_parents,"facet_children":[[k,v] for k,v in sorted(r.facet_children.items())],"warnings":r.warnings}
            return OperationResult("ok",signature,metrics=metrics,mesh=r.mesh)
        if op in ("repair_preview","repair"):
            from .repair import repair_preview, apply_preview
            options=dict(p);expected=options.pop("expected_plan_hash",None)
            r=repair_preview(mesh,**options)
            metrics={"plan_hash":r.plan_hash,"output_hash":r.mesh.digest,"edits":r.edits}
            if op=="repair_preview":return OperationResult("ok",signature,metrics=metrics)
            return OperationResult("ok",signature,metrics=metrics,mesh=apply_preview(mesh,r,expected))
        if op=="smooth":
            from .repair import smooth
            return OperationResult("ok",signature,mesh=smooth(mesh,**p))
        if op=="metadata":
            require(set(p)<={"groups","fields"},"unknown metadata keys")
            d=mesh.to_dict();d.update(p);m=Mesh.decode(json_bytes(d))
            return OperationResult("ok",signature,mesh=m)
        if op=="boundary":
            from .fields import boundary_manifest
            require(not p,"unexpected parameters")
            return OperationResult("ok",signature,metrics=boundary_manifest(mesh))
        if op=="convert_units":
            from .fields import convert_units
            return OperationResult("ok",signature,mesh=convert_units(mesh,**p))
        if op=="compare":
            from .compare import compare
            other=Mesh.decode(json_bytes(p["other"]));return OperationResult("ok",signature,metrics=compare(mesh,other,p.get("convert",False),p.get("parents")))
        if op=="exchange_roundtrip":
            from .exchange import write_mesh,read_mesh
            require(set(p)=={"format"} and p["format"] in ("canonical","vtu","gmsh22","gmsh41","stl"),"unsupported roundtrip format","unsupported")
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/("mesh."+{"canonical":"mesh","vtu":"vtu","gmsh22":"msh","gmsh41":"msh","stl":"stl"}[p["format"]])
                evidence=write_mesh(mesh,path,"sidecar",fmt=p["format"])
                result=read_mesh(path,fmt=p["format"])
                require(result.digest==mesh.digest,"exchange semantic mismatch","io_failure")
            return OperationResult("ok",signature,metrics=evidence,mesh=result)
        if op=="extract_surface":
            from .exchange import extract_surface
            require(not p,"unexpected surface parameters")
            result=extract_surface(mesh)
            return OperationResult("ok",signature,metrics={"scope":"explicit exterior surface extraction","source_hash":mesh.digest,"losses":["volume cells and volume-domain data not represented"]},mesh=result)
        if op=="study":
            from .compare import affine_field_study
            return OperationResult("ok",signature,metrics=affine_field_study(mesh,**p))
        if op=="slice":
            from .visualization import slice_mesh
            return OperationResult("ok",signature,metrics=slice_mesh(mesh,**p))
        raise MeshError("unknown operation","unsupported")
    except MeshError as exc:
        return OperationResult(exc.status,signature,(str(exc),))
    except (ValueError,TypeError,KeyError,IndexError,OverflowError) as exc:
        return OperationResult("invalid_input",signature,(str(exc),))
    except OSError as exc:
        return OperationResult("io_failure",signature,(str(exc),))

def execute(plan,mesh=None,cancel=None):
    """Enforce declared budgets and attach nonsemantic execution evidence."""
    started=time.perf_counter()
    from .domains import operation_limits
    with operation_limits(plan.budgets["points"],plan.budgets["cells"],plan.budgets["bytes"]):
        result=_execute(plan,mesh,cancel)
    if cancel and cancel():
        result=OperationResult("cancelled",plan.signature(),("cancelled before publication",))
    elif result.mesh is not None:
        m=result.mesh
        if len(m.points)>plan.budgets["points"] or len(m.cells)>plan.budgets["cells"] or len(m.encode())>plan.budgets["bytes"]:
            result=OperationResult("resource_limit",plan.signature(),("output operation budget exceeded",))
    elapsed=time.perf_counter()-started
    runtime=doctor()
    evidence={"contract":plan.execution_contract(),"elapsed_seconds":elapsed,
              "dependencies":runtime["dependencies"],"python":runtime["python"],"platform":runtime["platform"]}
    return replace(result,execution=_freeze(evidence))
