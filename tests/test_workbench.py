import time
import json
import threading
import urllib.request
import urllib.error
from aethermesh.workbench import create_server
from aethermesh.gallery import examples, run_example
from aethermesh import DomainSpec, generate
from aethermesh.visualization import slice_mesh, view_data
import pytest

def test_slice_and_view():
    for k in ("tet4","hex8"):
        m=generate(DomainSpec.box(1,1,1,1,1,1,k))
        assert slice_mesh(m)["area"]==pytest.approx(1)
        v=view_data(m,3);assert v["decimated"] and len(v["primitives"])==3
        assert set(p["cell_id"] for p in v["primitives"])<=set(m.cell_ids)

def test_gallery():
    assert len(examples())>=20
    for name in examples():assert run_example(name)["expected"]==examples()[name]["expected"]

def test_loopback_jobs(tmp_path):
    server=create_server(tmp_path,port=0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base="http://127.0.0.1:"+str(server.server_address[1])
    try:
        state=json.load(urllib.request.urlopen(base+"/api/state"))
        assert state["head"] is None
        html=urllib.request.urlopen(base+"/").read().decode();assert "AetherMesh" in html
        plan={"operation":"generate","input_hash":None,"parameters":{"kind":"rectangle","parameters":{"width":1,"height":1,"nx":1,"ny":1}},"version":1,"expected_revision":None}
        payload=json.dumps({"plan":plan,"revision":None}).encode()
        headers={"Content-Type":"application/json","Origin":base,"X-Aether-Token":state["csrf"]}
        with pytest.raises(urllib.error.HTTPError):urllib.request.urlopen(urllib.request.Request(base+"/api/jobs",data=payload,headers={"Content-Type":"application/json"}))
        response=json.load(urllib.request.urlopen(urllib.request.Request(base+"/api/jobs",data=payload,headers=headers)))
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            job=json.load(urllib.request.urlopen(base+"/api/job?id="+response["id"]))
            if job["state"] not in ("queued","running"):break
            time.sleep(.02)
        assert job["state"]=="completed",job
        assert json.load(urllib.request.urlopen(base+"/api/state"))["view"]["mesh_hash"]==job["result"]["output_hash"]
    finally:server.shutdown();server.server_close();server.jobs.close();thread.join()
