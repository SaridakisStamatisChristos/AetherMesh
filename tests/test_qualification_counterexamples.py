"""Supplementary independent counterexamples; runtime source is unchanged."""
import math,json
from dataclasses import replace
import numpy as np
import pytest
from aethermesh import Mesh,Group,Field,DomainSpec,generate,read_mesh,write_mesh,quality,validate,topology,cell_measures
from aethermesh.contracts import MeshError
from aethermesh.repair import repair_preview,smooth

def test_c5_real_inversion_proposal_backtracks():
    outer=[[0,0],[3,0],[3,1],[1,1],[1,3],[0,3]]
    m=Mesh(outer+[[.6,.6]],[[i,(i+1)%6,6] for i in range(6)],"tri3")
    assert validate(m)["status"]=="ok"
    proposal=m.points.copy();proposal[6]=np.mean(m.points[:6],axis=0)
    # Independent determinant of proposed fan, not the smoother's criterion.
    assert min((proposal[b,0]-proposal[a,0])*(proposal[c,1]-proposal[a,1])-(proposal[b,1]-proposal[a,1])*(proposal[c,0]-proposal[a,0]) for a,b,c in m.cells)<0
    n=smooth(m,10,1)
    assert validate(n)["status"]=="ok" and np.array_equal(n.points[:6],m.points[:6])
    assert np.array_equal(n.cells,m.cells)
    assert quality(n)["aggregate"]["min"]>=quality(m)["aggregate"]["min"]

def test_c5_weld_label_conflict():
    m=Mesh([[0,0],[1,0],[0,1],[.001,0],[1,-1],[0,-1]],[[0,1,2],[3,5,4]],"tri3",groups=[Group("anchor","Anchor",0,(0,))])
    with pytest.raises(MeshError,match="weld point group conflict"):
        repair_preview(m,weld_distance=.01)

def test_d1_high_order_vtu_refusal(tmp_path):
    import xml.etree.ElementTree as ET
    from aethermesh.exchange import _validate_vtu
    m=generate(DomainSpec.rectangle(1,1,1,1))
    p=tmp_path/"simple.vtu";write_mesh(m,p)
    root=ET.fromstring(p.read_bytes())
    root.find("./UnstructuredGrid/Piece/Cells/DataArray[@Name='types']").text="22 22"
    with pytest.raises(MeshError,match="high-order"):_validate_vtu(ET.tostring(root,encoding="utf-8"))

def test_d5_overlapping_physical_labels(tmp_path):
    m=generate(DomainSpec.rectangle(1,1,1,1))
    m=replace(m,groups=m.groups+(Group("region1","Region 1",2,(0,)),Group("region2","Region 2",2,(0,1))))
    for fmt in ("gmsh22","gmsh41","vtu"):
        p=tmp_path/(fmt+(".vtu" if fmt=="vtu" else ".msh"))
        report=write_mesh(m,p,loss_policy="reject",fmt=fmt)
        assert report["sidecar"] and read_mesh(p,fmt=fmt).digest==m.digest
        if fmt=="gmsh22":assert any("one physical tag" in s for s in report["losses"])

def test_a3_actual_atomic_replace_failure(tmp_path,monkeypatch):
    from aethermesh.projects import atomic_write
    p=tmp_path/"published";atomic_write(p,b"old")
    def fail(*args):raise OSError("injected replace failure")
    monkeypatch.setattr("aethermesh.projects.os.replace",fail)
    with pytest.raises(OSError):atomic_write(p,b"new")
    assert p.read_bytes()==b"old" and not list(tmp_path.glob(".stage-*"))

def test_f1_offline_report_references(tmp_path):
    from html.parser import HTMLParser
    from aethermesh.reports import report
    class Check(HTMLParser):
        def __init__(self):super().__init__();self.images=0;self.headers=0
        def handle_starttag(self,tag,attrs):
            d=dict(attrs)
            for key in ("src","href"):
                if key in d:assert d[key].startswith("data:") or d[key].startswith("#")
            if tag=="img":assert d.get("alt");self.images+=1
            if tag=="th":assert d.get("scope")=="col";self.headers+=1
    m=generate(DomainSpec.line(1,3));report(m,tmp_path)
    parser=Check();parser.feed((tmp_path/"report.html").read_text(encoding="utf-8"))
    assert parser.images==2 and parser.headers>0
