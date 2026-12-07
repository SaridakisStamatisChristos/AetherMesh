import numpy as np
import pytest
from aethermesh.contracts import MeshError
from aethermesh.domains import DomainSpec
from aethermesh.generate import generate
from aethermesh.topology import topology, cell_measures, facet_measure

def test_rectangle_and_line():
    line=generate(DomainSpec.line(2,4))
    assert len(line.points)==5 and np.allclose(cell_measures(line),.5)
    for k,n in (("tri3",4),("quad4",2)):
        mesh=generate(DomainSpec.rectangle(2,1,2,1,k))
        assert len(mesh.points)==6 and len(mesh.cells)==n
        assert np.isclose(sum(cell_measures(mesh)),2)
        assert len(topology(mesh)["boundary"])==6
        assert sorted(len(g.members) for g in mesh.groups)==[1,1,2,2]

def test_box():
    for k,n in (("tet4",6),("hex8",1)):
        m=generate(DomainSpec.box(1,1,1,1,1,1,k))
        assert len(m.cells)==n and np.allclose(cell_measures(m),1/n)
        m=generate(DomainSpec.box(1,1,1,2,2,2,k))
        assert np.isclose(sum(cell_measures(m)),1)
        assert np.isclose(sum(facet_measure(m,f) for f in topology(m)["boundary"]),6)
        assert topology(m)["euler"]==1

def test_annulus_and_extrusion():
    m=generate(DomainSpec.polygon([(0,0),(4,0),(4,4),(0,4)],[[(1,1),(1,3),(3,3),(3,1)]]))
    assert topology(m)["euler"]==0 and np.isclose(sum(cell_measures(m)),12)
    hole=next(g for g in m.groups if g.id=="hole_1")
    assert np.isclose(sum(facet_measure(m,k) for k in hole.members),8)
    e=generate(DomainSpec.extrusion(m,2))
    assert np.isclose(sum(cell_measures(e)),24)
    assert not topology(e)["orientation_conflicts"]
    for g in e.groups:
        a=sum(facet_measure(e,k) for k in g.members)
        assert np.isclose(a,{"top":12,"bottom":12,"side:outer":32,"side:hole_1":16}[g.id])

def test_convex_and_failures():
    m=generate(DomainSpec.convex([[0,0],[1,0],[0,1],[.2,.2]]))
    assert np.isclose(sum(cell_measures(m)),.5)
    for spec in (DomainSpec.rectangle(-1,1,1,1),DomainSpec.box(1,1,1,1000,1000,1000),DomainSpec.polygon([(0,0),(1,1),(0,1),(1,0)]),DomainSpec.convex([[0,0],[1,0],[2,0]])):
        with pytest.raises(MeshError): generate(spec)
