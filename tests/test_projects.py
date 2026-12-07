import concurrent.futures
import pytest
from aethermesh.contracts import Mesh, MeshError
from aethermesh.projects import Project

def test_conflict_and_integrity(tmp_path):
    p=Project(tmp_path)
    mesh=Mesh([[0],[1]],[[0,1]],"line2")
    initial=p.save(mesh,{"op":"import"},None)
    def save(i):
        try: return Project(tmp_path).save(mesh,{"i":i},initial)
        except MeshError as exc: return exc.status
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results=list(pool.map(save,[1,2]))
    assert results.count("conflict")==1
    assert p.load(initial).digest==mesh.digest
    assert p.load().digest==mesh.digest
    (tmp_path/"objects"/mesh.digest).write_bytes(b"bad")
    with pytest.raises(MeshError): p.load()

def test_path_escape(tmp_path):
    p=Project(tmp_path)
    with pytest.raises(MeshError): p.get("../escape")
