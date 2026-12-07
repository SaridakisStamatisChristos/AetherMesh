"""Shared typed dispatch: SDK, CLI and workbench use identical scientific operations."""
from dataclasses import dataclass, field, replace
import hashlib
import base64
import binascii
from pathlib import Path
import tempfile
from .contracts import Mesh, Group, Field, MeshError, require, json_bytes, strict_json, MAX_BYTES
from .topology import topology, cell_measures

@dataclass(frozen=True)
class OperationPlan:
    operation: str
    input_hash: str | None = None
    parameters: dict = field(default_factory=dict)
    version: int = 1
    expected_revision: str | None = None
    def __post_init__(self):
        require(type(self.version) is int and self.version==1,"unsupported operation version","unsupported")
        require(isinstance(self.operation,str) and isinstance(self.parameters,dict),"invalid operation")
        object.__setattr__(self,"parameters",strict_json(json_bytes(self.parameters)))
    def to_dict(self):
        return {"operation":self.operation,"input_hash":self.input_hash,"parameters":self.parameters,"version":self.version,"expected_revision":self.expected_revision}
    def signature(self):
        return hashlib.sha256(json_bytes(self.to_dict())).hexdigest()

@dataclass(frozen=True)
class OperationResult:
    status: str
    signature: str
    diagnostics: tuple = ()
    metrics: dict = field(default_factory=dict)
    mesh: object = None
    @property
    def output_hash(self):
        return self.mesh.digest if self.mesh is not None else hashlib.sha256(json_bytes(self.metrics)).hexdigest()
    def to_dict(self,include_mesh=False):
        result={"status":self.status,"signature":self.signature,"diagnostics":self.diagnostics,"metrics":self.metrics,"output_hash":self.output_hash}
        if include_mesh and self.mesh is not None:result["mesh"]=self.mesh.to_dict()
        return result

def _import(p):
    from .exchange import read_mesh
    require(set(p)<={"raw","sidecar","format","unit","coordinate_dimension","stl_vertex_policy"},"unknown import parameters")
    fmt=p.get("format","canonical");suffix={"canonical":".mesh","vtu":".vtu","gmsh22":".msh","gmsh41":".msh","stl":".stl"}.get(fmt)
    require(suffix is not None,"unsupported format","unsupported")
    try:
        require(isinstance(p["raw"],str) and len(p["raw"])<=MAX_BYTES*2,"import exceeds budget","resource_limit")
        data=base64.b64decode(p["raw"],validate=True)
        side=base64.b64decode(p["sidecar"],validate=True) if p.get("sidecar") else None
    except (binascii.Error,TypeError) as exc:raise MeshError("invalid base64 import") from exc
    require(len(data)<=MAX_BYTES and (side is None or len(side)<=MAX_BYTES),"import exceeds budget","resource_limit")
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/("input"+suffix);path.write_bytes(data)
        if side is not None:Path(str(path)+".aether.json").write_bytes(side)
        m=read_mesh(path,unit=p.get("unit"),fmt=fmt,coordinate_dimension=p.get("coordinate_dimension"),stl_vertex_policy=p.get("stl_vertex_policy","facet-local"))
    return m,{"raw_sha256":hashlib.sha256(data).hexdigest(),"sidecar_sha256":hashlib.sha256(side).hexdigest() if side else None}

def execute(plan,mesh=None,cancel=None):
    signature=plan.signature()
    try:
        if cancel and cancel():raise MeshError("cancelled","cancelled")
        if mesh is not None:require(plan.input_hash==mesh.digest,"input hash mismatch","conflict")
        else:require(plan.input_hash is None,"missing plan input","conflict")
        op=plan.operation;p=plan.parameters
        if op=="generate":
            from .domains import DomainSpec
            from .generate import generate
            require(mesh is None,"generation takes domain parameters only")
            m=generate(DomainSpec(**p),cancel=cancel)
            return OperationResult("ok",signature,mesh=m)
        if op=="import":
            from .validate import validate
            require(mesh is None,"import takes no mesh input")
            m,metrics=_import(p);r=validate(m);metrics["validation"]=r
            if r["status"]!="ok":return OperationResult(r["status"],signature,("Imported mesh rejected; raw evidence retained",),metrics)
            return OperationResult("ok",signature,metrics=metrics,mesh=m)
        if op=="gallery":
            from .gallery import run_example
            require(mesh is None,"gallery takes no input mesh")
            result=run_example(p["name"])
            return OperationResult("ok",signature,metrics={"steps":result["steps"],"expected":result["expected"]},mesh=result["mesh"])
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
