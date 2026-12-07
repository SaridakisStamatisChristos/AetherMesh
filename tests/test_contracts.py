import numpy as np
import pytest
from aethermesh.contracts import Mesh, Field, Group, MeshError

@pytest.mark.parametrize("kind,points,cells",[
 ("line2",[[0],[1]],[[0,1]]),
 ("tri3",[[0,0],[1,0],[0,1]],[[0,1,2]]),
 ("tri3",[[0,0,1],[1,0,1],[0,1,1]],[[0,1,2]]),
 ("quad4",[[0,0],[1,0],[1,1],[0,1]],[[0,1,2,3]]),
 ("tet4",[[0,0,0],[1,0,0],[0,1,0],[0,0,1]],[[0,1,2,3]]),
 ("hex8",[[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]],[[0,1,2,3,4,5,6,7]])])
def test_roundtrip(kind,points,cells):
    m=Mesh(points,cells,kind,fields=(Field("T","point",tuple(range(len(points))),"K","intensive",tuple([True]*len(points)),"linear"),),groups=(Group("a","A",0,(0,)),Group("b","B",0,(0,))))
    assert Mesh.decode(m.encode()).digest==m.digest
    assert Mesh.decode(m.encode()).groups==m.groups
    with pytest.raises(ValueError):
        m.points.setflags(write=True)

@pytest.mark.parametrize("cells",[[[True,1]], [[-1,1]], [[0,2]], [[0,1.0]]])
def test_index_rejection(cells):
    with pytest.raises(MeshError): Mesh([[0],[1]],cells,"line2")

def test_bad_schema():
    for kwargs in ({"point_ids":[1,1]},{"fields":(Field("x","point",(1,)),)},{"groups":(Group("g","g",3,(0,)),)},{"schema_version":2}):
        with pytest.raises(MeshError): Mesh([[0],[1]],[[0,1]],"line2",**kwargs)
    with pytest.raises(MeshError): Mesh([[0],[float("nan")]],[[0,1]],"line2")
    with pytest.raises(MeshError): Mesh.decode(b'{"schema_version":1,"schema_version":2}')
    assert Mesh([[0],[1]],[[0,1]],"line2",unit="mm").digest != Mesh([[0],[1]],[[0,1]],"line2",unit="m").digest
