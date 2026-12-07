from dataclasses import replace
import pytest
import numpy as np
from aethermesh import DomainSpec, generate, Field, Mesh
from aethermesh.exchange import read_mesh, write_mesh, extract_surface
from aethermesh.fields import boundary_manifest, convert_units
from aethermesh.compare import compare

@pytest.mark.parametrize("kind",["tri3","quad4","tet4","hex8"])
def test_vtu_and_neutral(tmp_path,kind):
    m=generate(DomainSpec.rectangle(1,1,1,1,kind) if kind in ("tri3","quad4") else DomainSpec.box(1,1,1,1,1,1,kind))
    m=replace(m,fields=(Field("T","point",tuple(range(len(m.points))),"K","intensive",None,"linear"),))
    for suffix in (".mesh",".vtu"):
        p=tmp_path/("mesh"+suffix)
        write_mesh(m,p)
        assert read_mesh(p).digest==m.digest
    assert compare(m,m)["measure_delta"]==0

@pytest.mark.parametrize("fmt",["gmsh22","gmsh41"])
def test_gmsh(tmp_path,fmt):
    m=generate(DomainSpec.rectangle(2,1,2,1))
    p=tmp_path/"test.msh"
    write_mesh(m,p,fmt=fmt)
    assert read_mesh(p).digest==m.digest
    p.write_bytes(p.read_bytes()+b"\n")
    with pytest.raises(ValueError):read_mesh(p)

def test_stl(tmp_path):
    m=extract_surface(Mesh([[0,0,0],[1,0,0],[0,1,0],[0,0,1]],[[0,1,2,3]],"tet4"))
    p=tmp_path/"shell.stl";write_mesh(m,p)
    assert read_mesh(p).digest==m.digest
    (tmp_path/"shell.stl.aether.json").unlink()
    with pytest.raises(ValueError):read_mesh(p)
    local=read_mesh(p,unit="m");exact=read_mesh(p,unit="m",stl_vertex_policy="exact")
    assert len(local.points)==12 and len(exact.points)==4

def test_units():
    m=generate(DomainSpec.rectangle(1,1,1,1))
    n=convert_units(m,"cm")
    assert np.isclose(boundary_manifest(n)["groups"][0]["measure"],100)
    with pytest.raises(ValueError):compare(m,n)
    assert compare(m,n,convert=True)["measure_delta"]==pytest.approx(0)
