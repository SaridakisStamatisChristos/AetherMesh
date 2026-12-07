import json,zipfile
import pytest
from aethermesh import DomainSpec,generate,OperationPlan,MeshError
from aethermesh.reports import report
from aethermesh.bundles import bundle,replay,load_bundle,animation_capability
from aethermesh.cli import main
from aethermesh.gallery import examples

def test_report_and_replay(tmp_path):
    p=OperationPlan("generate",parameters={"kind":"rectangle","bounds":[[0,2],[0,1]],"resolution":[2,1],"cell_type":"tri3"})
    # Use a known admitted fixture through shared gallery rather than assume domain aliases.
    from aethermesh.gallery import run_example
    names=[e["name"] for e in examples()] if isinstance(examples(),list) else list(examples())
    for name in names:
        try:
            r=run_example(name)
            if r["mesh"] is not None and r["mesh"].cell_type=="tri3":break
        except (MeshError,KeyError,TypeError):continue
    else:pytest.fail("no triangular fixture")
    m=r["mesh"];out=tmp_path/"report";manifest=report(m,out)
    assert manifest["mesh_hash"]==m.digest
    assert (out/"mesh.png").read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"
    assert len(json.loads((out/"report.json").read_text())["quality"]["rows"])==len(m.cells)
    plan=OperationPlan("quality",m.digest);archive=tmp_path/"research.zip";bundle(plan,archive,m)
    assert replay(archive)["matched"]
    with zipfile.ZipFile(archive,"a") as z:z.writestr("../escape","bad")
    with pytest.raises(MeshError):load_bundle(archive)
def test_optional_animation(monkeypatch):
    monkeypatch.setattr("shutil.which",lambda n:None)
    assert animation_capability()["status"]=="unsupported"


def test_refine_replay_integer_ancestry_and_plan_metadata(tmp_path):
    m=generate(DomainSpec.rectangle(2,1,4,3))
    p=OperationPlan("refine",m.digest,{"strategy":"marked","marked":[0]},seed=73,budgets={"points":500,"cells":500,"bytes":1000000})
    target=tmp_path/"refine.zip"
    manifest=bundle(p,target,m)
    assert manifest["seed"]==73 and manifest["budgets"]==p.budgets
    outcome=replay(target)
    assert outcome["matched"],outcome
    assert outcome["actual"]["output_hash"]==outcome["expected"]["output_hash"]
