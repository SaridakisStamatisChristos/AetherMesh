import pytest
import numpy as np
from aethermesh import DomainSpec, Mesh, Field, generate, OperationPlan, execute, refine, read_mesh, write_mesh
from aethermesh.contracts import MeshError
from dataclasses import replace

def test_plan_preflight_before_allocation(monkeypatch):
    from aethermesh import generate as public_generate
    import importlib
    gen=importlib.import_module("aethermesh.generate")
    p=OperationPlan("generate",parameters={"kind":"rectangle","parameters":{"width":1,"height":1,"nx":100,"ny":100}},budgets={"points":4,"cells":2,"bytes":10000})
    def forbidden(*args,**kwargs):raise AssertionError("allocated grid before budget rejection")
    monkeypatch.setattr(gen,"axis",forbidden)
    assert execute(p).status=="resource_limit"

def test_refine_plan_preflight(monkeypatch):
    m=generate(DomainSpec.rectangle(1,1,1,1))
    p=OperationPlan("refine",m.digest,budgets={"points":100,"cells":4,"bytes":100000})
    import importlib
    mod=importlib.import_module("aethermesh.refine")
    monkeypatch.setattr(mod,"_once",lambda *a,**k:pytest.fail("refinement allocated before rejecting cell budget"))
    assert execute(p,m).status=="resource_limit"

def test_unsupported_extrusion_and_domain_keys():
    m=generate(DomainSpec.rectangle(1,1,1,1))
    for k in ("twist","path","layers"):
        with pytest.raises(MeshError,match="unsupported domain parameters"):
            DomainSpec("extrusion",{"base":m.to_dict(),"height":2,k:1},cell_type="tet4")

def test_vtu_precision_roundtrip(tmp_path):
    m=generate(DomainSpec.rectangle(1,1,100,100))
    m=replace(m,fields=(Field("u","point",tuple(float(x)*0.12345678901234567 for x in m.points[:,0])),))
    p=tmp_path/"precision.vtu";write_mesh(m,p)
    assert read_mesh(p).digest==m.digest
    native=read_mesh(p,unit="m",coordinate_dimension=2)
    (tmp_path/"precision.vtu.aether.json").unlink()
    native=read_mesh(p,unit="m",coordinate_dimension=2)
    assert np.array_equal(native.points,m.points)
    assert native.fields[0].values==m.fields[0].values
