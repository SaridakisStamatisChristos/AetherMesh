"""Independent stdlib consumer of the neutral boundary manifest."""
import hashlib
import json
import sys
from pathlib import Path
mesh=Path(sys.argv[1]).read_bytes()
manifest=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
assert manifest["schema"]==1
assert hashlib.sha256(mesh).hexdigest()==manifest["mesh_hash"]
for group in manifest["groups"]:
    print(group["id"],group["dimension"],group["measure"],group["measure_unit"])
