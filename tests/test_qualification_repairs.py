import pytest
import numpy as np
from aethermesh import DomainSpec, Mesh, Field, generate, OperationPlan, execute, refine, read_mesh, write_mesh
from aethermesh.contracts import MeshError
from dataclasses import replace

def test_plan_preflight_before_allocation(monkeypatch):
    from aethermesh import generate as public_generate
    import importlib
    gen=importlib.import_module("aethermesh.generate")
    p=OperationPlan("generate",parameters={"kind":"rectangle","parameters":{"width":1,"height":1,"nx":100,"ny":100}},budgets={"points":4,"cells":2,"bytes":10000})
    def forbidden(*args,**kwargs):raise AssertionError("allocated grid before budget rejection")
    monkeypatch.setattr(gen,"axis",forbidden)
    assert execute(p).status=="resource_limit"

def test_refine_plan_preflight(monkeypatch):
    m=generate(DomainSpec.rectangle(1,1,1,1))
    p=OperationPlan("refine",m.digest,budgets={"points":100,"cells":4,"bytes":100000})
    import importlib
    mod=importlib.import_module("aethermesh.refine")
    monkeypatch.setattr(mod,"_once",lambda *a,**k:pytest.fail("refinement allocated before rejecting cell budget"))
    assert execute(p,m).status=="resource_limit"

def test_unsupported_extrusion_and_domain_keys():
    m=generate(DomainSpec.rectangle(1,1,1,1))
    for k in ("twist","path","layers"):
        with pytest.raises(MeshError,match="unsupported domain parameters"):
            DomainSpec("extrusion",{"base":m.to_dict(),"height":2,k:1},cell_type="tet4")

def test_vtu_precision_roundtrip(tmp_path):
    m=generate(DomainSpec.rectangle(1,1,100,100))
    m=replace(m,fields=(Field("u","point",tuple(float(x)*0.12345678901234567 for x in m.points[:,0])),))
    p=tmp_path/"precision.vtu";write_mesh(m,p)
    assert read_mesh(p).digest==m.digest
    native=read_mesh(p,unit="m",coordinate_dimension=2)
    (tmp_path/"precision.vtu.aether.json").unlink()
    native=read_mesh(p,unit="m",coordinate_dimension=2)
    assert np.array_equal(native.points,m.points)
    assert native.fields[0].values==m.fields[0].values

def test_invalid_overlap_never_decimated():
    from aethermesh.visualization import view_data
    m=Mesh([[0,0],[2,0],[0,2],[.5,.5],[1,.5],[.5,1],[9,9]],[[0,1,2],[3,4,5]],"tri3",point_ids=[10,11,12,13,14,15,16],cell_ids=[100,200])
    v=view_data(m,2)
    assert {p["cell_id"] for p in v["primitives"] if p["invalid"]}=={100,200}
    assert v["invalid_point_ids"]==[16]
    with pytest.raises(MeshError,match="too many invalid"):
        view_data(m,1)

def test_workbench_exact_int64_wire_ids(tmp_path):
    import json,threading,urllib.request
    from aethermesh.workbench import create_server
    s=create_server(tmp_path,port=0)
    m=Mesh([[0,0],[1,0],[0,1]],[[0,1,2]],"tri3",point_ids=[2**53+1,2**53+3,2**53+5],cell_ids=[2**53+7])
    s.project.save(m,{},None)
    t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:
        base="http://127.0.0.1:"+str(s.server_address[1])
        state=json.load(urllib.request.urlopen(base+"/api/state"))
        assert state["view"]["point_ids"]==[str(i) for i in m.point_ids]
        assert state["view"]["primitives"][0]["cell_id"]==str(2**53+7)
        plan={"operation":"refine","input_hash":m.digest,"parameters":{"strategy":"marked","marked":[str(2**53+7)]},"expected_revision":state["head"]}
        data=json.dumps({"plan":plan,"revision":state["head"]}).encode()
        req=urllib.request.Request(base+"/api/jobs",data=data,headers={"Content-Type":"application/json","Origin":base,"X-Aether-Token":state["csrf"]})
        jid=json.load(urllib.request.urlopen(req))["id"]
        import time
        for _ in range(200):
            j=s.jobs.get(jid)
            if j["state"] not in ("queued","running"):break
            time.sleep(.025)
        assert j["state"]=="completed",j
        assert s.project.load().digest==refine(m,"marked",marked=[2**53+7]).mesh.digest
    finally:s.shutdown();s.server_close();s.jobs.close();t.join()

def test_gallery_exchange_surface_and_analytic():
    from aethermesh.gallery import examples,run_example
    from aethermesh import cell_measures
    for name in ("surface-stl","exchange-canonical","exchange-vtu","exchange-gmsh22","exchange-gmsh41","affine-study","comparison-identical","invalid-overlap"):
        r=run_example(name)
        assert r["expected"]==examples()[name]["expected"]
        expected=examples()[name].get("analytic",{})
        if "area" in expected:assert sum(cell_measures(r["mesh"]))==pytest.approx(expected["area"])
        if "cells" in expected:assert len(r["mesh"].cells)==expected["cells"]
        if "max_abs_error" in expected:assert r["steps"][-1]["metrics"]["max_abs_error"]==0
        if "measure_delta" in expected:assert r["steps"][-1]["metrics"]["measure_delta"]==0
    d=examples()["rectangle-tri"]
    d["steps"][0]["parameters"]["parameters"]["width"]=3
    r=execute(OperationPlan("gallery",parameters={"name":"rectangle-tri","definition":d}))
    assert r.status=="ok" and sum(cell_measures(r.mesh))==pytest.approx(3)

def test_archive_import_raw_and_missing_output(tmp_path):
    import base64,json,zipfile
    from aethermesh.bundles import bundle,load_bundle,replay
    m=generate(DomainSpec.line(1,2))
    p=OperationPlan("import",parameters={"format":"canonical","raw":base64.b64encode(m.encode()).decode()},seed=17)
    target=tmp_path/"raw.zip"
    bundle(p,target)
    with zipfile.ZipFile(target) as z:entries={k:z.read(k) for k in z.namelist()}
    assert entries["import-raw.bin"]==m.encode()
    assert replay(target)["matched"]
    manifest=json.loads(entries["manifest.json"])
    del manifest["files"]["output.mesh"];del entries["output.mesh"]
    entries["manifest.json"]=json.dumps(manifest).encode()
    with zipfile.ZipFile(target,"w") as z:
        for k,v in entries.items():z.writestr(k,v)
    with pytest.raises(MeshError,match="missing output"):
        load_bundle(target)

def test_animation_optional(tmp_path,monkeypatch):
    from aethermesh.bundles import animate_refinement,animation_capability
    m=generate(DomainSpec.rectangle(1,1,1,1))
    if animation_capability()["available"]:
        r=animate_refinement(m,tmp_path/"refine.mp4",1,2)
        assert r["frames"]==2 and b"ftyp" in (tmp_path/"refine.mp4").read_bytes()[:32]
        assert r["mesh_hashes"]==[m.digest,refine(m).mesh.digest]
    monkeypatch.setattr("shutil.which",lambda n:None)
    with pytest.raises(MeshError,match="unavailable"):animate_refinement(m,tmp_path/"absent.mp4")
    assert not (tmp_path/"absent.mp4").exists()

def test_estimated_memory_and_minimum_byte_preflight(monkeypatch):
    from aethermesh.domains import estimate_resources,budget
    assert estimate_resources(50000,100000)["estimated_working_set_bytes"]<1024**3
    with pytest.raises(MeshError,match="working set"):budget(500000,1000000)
    import importlib
    g=importlib.import_module("aethermesh.generate")
    monkeypatch.setattr(g,"axis",lambda *a,**k:pytest.fail("allocation before byte rejection"))
    plan=OperationPlan("generate",parameters={"kind":"rectangle","parameters":{"width":1,"height":1,"nx":100,"ny":100}},budgets={"points":20000,"cells":30000,"bytes":100})
    assert execute(plan).status=="resource_limit"

def test_plan_nested_immutability_and_export_copy():
    p=OperationPlan("generate",parameters={"kind":"rectangle","parameters":{"width":1,"height":1,"nx":1,"ny":1}})
    original=p.signature()
    with pytest.raises(TypeError):p.parameters["parameters"]["width"]=2
    with pytest.raises(TypeError):p.budgets["points"]=1
    d=p.to_dict();d["parameters"]["parameters"]["width"]=3
    assert p.signature()==original

def test_job_owner_prevents_recovery_of_live_worker(tmp_path):
    from aethermesh.jobs import JobManager
    from aethermesh import Project
    p=Project(tmp_path);a=JobManager(p)
    try:
        with pytest.raises(MeshError,match="active worker owner"):JobManager(p)
    finally:a.close()
    b=JobManager(p);b.close()

def test_metric_only_integer_key_archive(tmp_path):
    from aethermesh.bundles import bundle,replay
    m=generate(DomainSpec.rectangle(1,1,3,3));r=refine(m)
    p=OperationPlan("compare",m.digest,{"other":r.mesh.to_dict(),"parents":r.parents})
    target=tmp_path/"compare.zip";bundle(p,target,m)
    assert replay(target)["matched"]
