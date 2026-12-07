import json,subprocess,sys
from pathlib import Path
from aethermesh import DomainSpec,generate,Mesh,OperationPlan,execute
from aethermesh.cli import main
from aethermesh.fields import boundary_manifest
from aethermesh.contracts import json_bytes
def test_cli_scientific_workflow(tmp_path,capsys):
    spec={"kind":"rectangle","cell_type":"tri3","unit":"m","parameters":{"width":2,"height":1,"nx":2,"ny":1}}
    plan=tmp_path/"domain.json";plan.write_text(json.dumps(spec))
    mesh=tmp_path/"rectangle.mesh";fine=tmp_path/"fine.mesh"
    assert main(["generate",str(plan),"--output",str(mesh)])==0
    assert Mesh.decode(mesh.read_bytes()).digest==generate(DomainSpec(**spec)).digest
    assert main(["refine",str(mesh),"--strategy","uniform","--levels","1","--output",str(fine)])==0
    assert main(["validate",str(fine),"--json"])==0
    q=tmp_path/"quality.json";assert main(["quality",str(fine),"--output",str(q)])==0
    assert json.loads(q.read_text())["status"]=="ok"
    comp=tmp_path/"comparison.json";assert main(["compare",str(mesh),str(fine),"--output",str(comp)])==0
    v=tmp_path/"fine.vtu";assert main(["convert",str(fine),str(v),"--loss-policy","reject"])==0
    project=tmp_path/"project.json";project.write_text(json.dumps(OperationPlan("generate",parameters=spec).to_dict()))
    archive=tmp_path/"research.zip";assert main(["bundle",str(project),str(archive)])==0
    assert main(["replay",str(archive)])==0
    bad=tmp_path/"bad.json";spec["parameters"]["nx"]=0;bad.write_text(json.dumps(spec));target=tmp_path/"bad.mesh"
    assert main(["generate",str(bad),"--output",str(target)])==2 and not target.exists()
def test_plan_budget():
    plan=OperationPlan("generate",parameters={"kind":"rectangle","parameters":{"width":1,"height":1,"nx":2,"ny":2}},budgets={"points":4,"cells":2,"bytes":10000})
    assert execute(plan).status=="resource_limit"
