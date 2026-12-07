import numpy as np
import pytest
from aethermesh import Mesh, DomainSpec, generate
from aethermesh.repair import repair_preview, apply_preview, smooth
from aethermesh.validate import validate

def test_explicit_repair():
    m=Mesh([[0,0],[1,0],[0,1],[5,5]],[[0,2,1],[0,2,1]],"tri3")
    before=m.digest
    p=repair_preview(m,duplicates=True,orphans=True,orient=True)
    n=apply_preview(m,p,p.plan_hash)
    assert m.digest==before and validate(n)["status"]=="ok"
    assert len(n.points)==3 and len(n.cells)==1
    with pytest.raises(ValueError):apply_preview(m,p,"bad")

def test_smoothing_boundary_fixed():
    m=generate(DomainSpec.rectangle(1,1,2,2))
    p=m.points.copy();p[4]+=[.1,.1];m=Mesh(p,m.cells,"tri3",groups=m.groups)
    n=smooth(m,.2,3)
    assert np.allclose(n.points[[0,1,2,3,5,6,7,8]],p[[0,1,2,3,5,6,7,8]])
    assert validate(n)["quality"]["aggregate"]["min"]>=validate(m)["quality"]["aggregate"]["min"]
