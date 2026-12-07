import json,threading,time,zipfile,sqlite3
from pathlib import Path
import pytest
from aethermesh import DomainSpec,generate,Mesh,MeshError,OperationPlan,Project,read_mesh,write_mesh
from aethermesh.bundles import bundle,load_bundle,replay
from aethermesh.jobs import JobManager
from aethermesh.exchange import _validate_vtu

def test_sparse_independent_msh(tmp_path):
    p=tmp_path/"triangle.msh"
    p.write_text("""$MeshFormat
2.2 0 8
$EndMeshFormat
$PhysicalNames
2
1 17 "wall"
2 23 "domain"
$EndPhysicalNames
$Nodes
3
100000000000 0 0 0
200000000000 1 0 0
300000000000 0 1 0
$EndNodes
$Elements
2
1 1 2 17 1 100000000000 200000000000
2 2 2 23 2 100000000000 200000000000 300000000000
$EndElements
""")
    m=read_mesh(p,unit="m",coordinate_dimension=2)
    assert list(m.point_ids)==[100000000000,200000000000,300000000000]
    assert {g.id:g.dimension for g in m.groups}=={"gmsh:1:17":1,"gmsh:2:23":2}
    assert m.groups[0].members==((100000000000,200000000000),)

def test_xml_and_sidecar(tmp_path):
    for x in (b'<!DOCTYPE foo [<!ENTITY x SYSTEM "file:///etc/passwd">]><foo/>','<?xml version="1.0"?><!DOCTYPE a><a/>'.encode("utf-16")):
        with pytest.raises(MeshError):_validate_vtu(x)
    m=generate(DomainSpec.rectangle(1,1,1,1));p=tmp_path/"a.vtu";write_mesh(m,p,"sidecar")
    side=Path(str(p)+".aether.json");d=json.loads(side.read_text());d["mesh"]["unit"]="cm";side.write_text(json.dumps(d))
    with pytest.raises(MeshError):read_mesh(p)
    with pytest.raises(MeshError):write_mesh(m,p,"allow")

def test_archive_tamper_missing_schema(tmp_path):
    m=generate(DomainSpec.line(1,2));p=tmp_path/"a.zip";bundle(OperationPlan("measure",m.digest),p,m)
    with zipfile.ZipFile(p) as z:entries={k:z.read(k) for k in z.namelist()}
    for key,raw in (("result.json",b"{}"),("manifest.json",b'{"schema":2}'),("input.mesh",None)):
        q=tmp_path/"tamper.zip"
        with zipfile.ZipFile(q,"w") as z:
            for k,v in entries.items():
                if k==key:
                    if raw is not None:z.writestr(k,raw)
                else:z.writestr(k,v)
        with pytest.raises(MeshError):load_bundle(q)

def test_atomic_head_and_conflict(tmp_path,monkeypatch):
    p=Project(tmp_path);m=generate(DomainSpec.line(1,2));rev=p.save(m,{"a":1},None)
    def fail(*a):raise OSError("injected interrupted publication")
    monkeypatch.setattr("aethermesh.projects.atomic_write",fail)
    with pytest.raises(OSError):p.save(generate(DomainSpec.line(2,2)),{},rev)
    assert p.head==rev and p.load().digest==m.digest

def test_job_queue_cancel_failure_recovery(tmp_path,monkeypatch):
    p=Project(tmp_path);jm=JobManager(p,max_queue=2)
    started=threading.Event();release=threading.Event()
    from aethermesh.operations import OperationResult
    def slow(plan,mesh,cancel):
        started.set();release.wait(5)
        if cancel():return OperationResult("cancelled",plan.signature())
        raise RuntimeError("injected worker failure")
    monkeypatch.setattr("aethermesh.jobs.execute",slow)
    plan=OperationPlan("generate",parameters={})
    a=jm.submit(plan);assert started.wait(5)
    b=jm.submit(plan)
    with pytest.raises(MeshError):jm.submit(plan)
    assert jm.cancel(b);assert jm.cancel(a);release.set();jm.close()
    assert jm.get(a)["state"]==jm.get(b)["state"]=="cancelled" and p.head is None
    jm=JobManager(p);j=jm.submit(plan);jm.close();assert jm.get(j)["state"]=="failed"
    with sqlite3.connect(p.db) as c:
        data=json.loads(c.execute("select payload from jobs where id=?",(j,)).fetchone()[0]);data["state"]="running"
        c.execute("update jobs set payload=? where id=?",(json.dumps(data),j))
    jm=JobManager(p);assert jm.get(j)["state"]=="interrupted";jm.close()
