import json
from aethermesh import Mesh, OperationPlan, execute
from aethermesh.cli import main

def test_cli_parity(tmp_path,capsys):
    m=Mesh([[0],[2]],[[0,1]],"line2")
    path=tmp_path/"line.mesh";path.write_bytes(m.encode())
    p=OperationPlan("topology",m.digest)
    r=execute(p,m)
    assert main(["topology",str(path)])==0
    result=json.loads(capsys.readouterr().out)
    assert result["signature"]==r.signature and result["output_hash"]==r.output_hash
    assert execute(OperationPlan("topology","0"*64),m).status=="conflict"
