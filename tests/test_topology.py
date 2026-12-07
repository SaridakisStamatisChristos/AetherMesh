from fractions import Fraction
import numpy as np
from aethermesh.contracts import Mesh
from aethermesh.predicates import orientation, simplex_measure
from aethermesh.topology import topology, cell_measures

def test_exact_sign():
    p=[[0.,0.],[1.,1.],[2.,np.nextafter(2.,3.)]]
    expected=Fraction(p[2][1])-2
    assert expected>0 and orientation(p)==1
    assert orientation([p[0],p[2],p[1]])==-1
    assert orientation([[0,0],[1,1],[2,2]])==0

def test_neighbour_tets():
    m=Mesh([[0,0,0],[1,0,0],[0,1,0],[0,0,1],[0,0,-1]],[[0,1,2,3],[0,2,1,4]],"tet4")
    t=topology(m)
    assert t["interior"]==[(0,1,2)] and not t["orientation_conflicts"]
    assert t["euler"]==1 and t["components"]==1
    assert np.allclose(cell_measures(m),[1/6,1/6])

def test_nonmanifold_and_surface():
    p=[[0,0,0],[1,0,0],[0,1,0],[0,-1,0],[0,0,1]]
    m=Mesh(p,[[0,1,2],[1,0,3],[0,1,4]],"tri3")
    assert topology(m)["nonmanifold"]==[(0,1)]
    shell=Mesh(p[:3]+[p[4]],[[0,2,1],[0,1,3],[1,2,3],[2,0,3]],"tri3")
    assert topology(shell)["euler"]==2
    assert not topology(shell)["boundary"]
