import math
import numpy as np
import pytest
from aethermesh import Mesh, DomainSpec, generate
from aethermesh.quality import quality
from aethermesh.validate import validate

def test_regular_metrics():
    t=Mesh([[0,0],[1,0],[.5,math.sqrt(3)/2]],[[0,1,2]],"tri3")
    r=quality(t)["rows"][0]
    assert r["mean_ratio"]==pytest.approx(1)
    assert r["min_angle"]==pytest.approx(60)
    p=[[0,0,0],[1,0,0],[.5,math.sqrt(3)/2,0],[.5,math.sqrt(3)/6,math.sqrt(2/3)]]
    r=quality(Mesh(p,[[0,1,2,3]],"tet4"))["rows"][0]
    assert r["mean_ratio"]==pytest.approx(1)
    assert r["min_dihedral"]==pytest.approx(math.degrees(math.acos(1/3)))
    for k in ("quad4","hex8"):
        m=generate(DomainSpec.rectangle(1,1,1,1,k) if k=="quad4" else DomainSpec.box(1,1,1,1,1,1,k))
        r=quality(m)["rows"][0]
        assert r["minimum_scaled_jacobian"]==pytest.approx(1) and r["interior_certified"]

def test_invalid_and_overlap():
    m=Mesh([[0,0],[2,0],[0,2],[.5,.5],[1,.5],[.5,1]],[[0,1,2],[3,4,5]],"tri3")
    assert validate(m)["issues"]["overlapping_cells"]==[(0,1)]
    m=Mesh([[0,0],[1,0],[0,1]],[[0,2,1]],"tri3")
    assert validate(m)["issues"]["invalid_cells"]==[0]
    m=Mesh([[0,0],[1,1],[0,1],[1,0]],[[0,1,2,3]],"quad4")
    assert validate(m)["status"]!="ok"

def test_warped_hex_uncertified():
    m=generate(DomainSpec.box(1,1,1,1,1,1,"hex8"))
    p=m.points.copy();p[m.cells[0,6],2]=1.1
    warped=Mesh(p,m.cells,"hex8")
    assert validate(warped)["status"]=="quality_rejected"
    assert not validate(warped)["solver_ready"]
