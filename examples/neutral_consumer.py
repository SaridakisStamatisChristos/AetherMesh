"""Standalone neutral consumer: Python standard library only."""
import argparse,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("mesh");p.add_argument("boundary");a=p.parse_args()
raw=Path(a.mesh).read_bytes();mesh=json.loads(raw);boundary=json.loads(Path(a.boundary).read_bytes())
assert hashlib.sha256(raw).hexdigest()==boundary["mesh_hash"]
assert mesh["unit"]==boundary["length_unit"]
ids=set(mesh["point_ids"]);cells=set(mesh["cell_ids"])
for g in boundary["groups"]:
    assert g["measure"]>=0
    for member in g["members"]:
        if g["dimension"]==0:assert member in ids
        elif isinstance(member,list):assert set(member)<=ids
        else:assert member in cells
print(json.dumps({"mesh_hash":boundary["mesh_hash"],"groups":len(boundary["groups"]),"cells":len(cells),"unit":mesh["unit"]}))
