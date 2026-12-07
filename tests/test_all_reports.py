import csv,json,math
from pathlib import Path
import pytest
from aethermesh import DomainSpec,generate,Mesh,report,cell_measures
from aethermesh.exchange import extract_surface
@pytest.mark.parametrize("kind",["line2","tri3","quad4","tet4","hex8","surface","invalid"])
def test_all_report_types(kind,tmp_path):
    if kind=="line2":m=generate(DomainSpec.line(1,3))
    elif kind in ("tri3","quad4"):m=generate(DomainSpec.rectangle(1,1,1,1,kind))
    elif kind in ("tet4","hex8"):m=generate(DomainSpec.box(1,1,1,1,1,1,kind))
    elif kind=="surface":m=extract_surface(generate(DomainSpec.box(1,1,1,1,1,1)))
    else:m=Mesh([[0,0],[1,0],[0,1]],[[0,2,1]],"tri3")
    result=report(m,tmp_path)
    rows=list(csv.DictReader((tmp_path/"quality.csv").open()))
    assert len(rows)==len(m.cells)
    assert math.isclose(sum(float(r["measure"]) for r in rows),sum(cell_measures(m)))
    assert (result["status"]!="ok")==(kind=="invalid")
    data=json.loads((tmp_path/"report.json").read_text())
    assert sum(data["quality"]["aggregate"]["histogram"]["counts"])==len(rows)
    html=(tmp_path/"report.html").read_text()
    assert "data:image/png;base64" in html and "not solver certification" in html
