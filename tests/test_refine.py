from dataclasses import replace
import math
import numpy as np
import pytest
from aethermesh import Mesh, Field, Group, DomainSpec, generate
from aethermesh.refine import refine
from aethermesh.topology import topology, cell_measures
from aethermesh.validate import validate

def test_marked_conforming_fields():
    m=generate(DomainSpec.rectangle(1,1,1,1))
    v=tuple(2*x-3*y+1 for x,y in m.points)
    m=replace(m,fields=(Field("f","point",v,"1","intensive",None,"linear"),Field("mass","cell",(4,8),"kg","extensive",None,"measure")))
    r=refine(m,"marked",marked=[0]);n=r.mesh
    assert len(n.cells)==6 and validate(n)["status"]=="ok"
    assert np.isclose(sum(cell_measures(n)),1)
    f=next(f for f in n.fields if f.name=="f")
    assert np.allclose(f.values,2*n.points[:,0]-3*n.points[:,1]+1)
    assert sum(next(f for f in n.fields if f.name=="mass").values)==pytest.approx(12)
    assert len(topology(n)["boundary"])==6

def test_tetra_conservation():
    m=Mesh([[0,0,0],[1,0,0],[0,1,0],[0,0,1]],[[0,1,2,3]],"tet4",fields=(Field("mass","cell",(8,),"kg","extensive",None,"measure"),))
    r=refine(m)
    assert len(r.mesh.points)==10 and len(r.mesh.cells)==8
    assert np.allclose(cell_measures(r.mesh),1/48)
    assert r.mesh.fields[0].values==pytest.approx((1,)*8)
    assert len(topology(r.mesh)["boundary"])==16
    m=generate(DomainSpec.box(1,1,1,1,1,1))
    n=refine(m).mesh
    assert not topology(n)["orientation_conflicts"]
    assert np.isclose(sum(cell_measures(n)),1)
    assert len(topology(n)["boundary"])==48

def test_surface_and_cancel():
    m=Mesh([[0,0,1],[1,0,1],[0,1,1]],[[0,1,2]],"tri3")
    n=refine(m).mesh
    assert len(n.points)==6 and len(n.cells)==4 and np.isclose(sum(cell_measures(n)),.5)
    with pytest.raises(ValueError):refine(m,cancel=lambda:True)
