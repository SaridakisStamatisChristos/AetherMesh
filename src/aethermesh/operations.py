"""Typed operation dispatch and stable deterministic signatures."""
from dataclasses import dataclass, field
import hashlib
from .contracts import MeshError, require, json_bytes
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
        json_bytes(self.parameters)
    def signature(self):
        return hashlib.sha256(json_bytes({"operation":self.operation,"input_hash":self.input_hash,
                      "parameters":self.parameters,"version":self.version,"expected_revision":self.expected_revision})).hexdigest()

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

def execute(plan,mesh=None):
    signature=plan.signature()
    try:
        if mesh is not None:
            require(plan.input_hash==mesh.digest,"input hash mismatch","conflict")
        if plan.operation=="topology":
            require(mesh is not None and not plan.parameters,"topology needs a mesh and no parameters")
            return OperationResult("ok",signature,metrics=topology(mesh))
        if plan.operation=="measure":
            require(mesh is not None and not plan.parameters,"measure needs a mesh and no parameters")
            return OperationResult("ok",signature,metrics={"measure":cell_measures(mesh).tolist()})
        raise MeshError("unknown operation","unsupported")
    except MeshError as exc:
        return OperationResult(exc.status,signature,(str(exc),))
