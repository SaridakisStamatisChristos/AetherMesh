"""Independent acceptance anchors: exact IDs, analytic geometry, labels and conservation."""
import json,math,sys,subprocess
from dataclasses import replace
from pathlib import Path
import numpy as np
import pytest
from aethermesh import Mesh,Field,Group,DomainSpec,generate,refine,validate,topology,cell_measures,quality,read_mesh,write_mesh,OperationPlan,execute,Project
from aethermesh.contracts import MeshError,facet_keys
from aethermesh.fields import boundary_manifest
from aethermesh.compare import compare,affine_field_study
from aethermesh.exchange import extract_surface
from aethermesh.repair import repair_preview,smooth

def test_a2_reorder_identity_and_rejections():
    m=Mesh([[0,0],[1,0],[0,1]],[[0,1,2]],"tri3",point_ids=[20,21,22],cell_ids=[91],groups=[Group("a","A",2,(91,))],fields=[Field("t","point",(1,2,3),mask=(True,False,True))])
    n=Mesh(m.points[[2,0,1]],[[1,2,0]],"tri3",point_ids=[22,20,21],cell_ids=[91],groups=m.groups,fields=[replace(m.fields[0],values=(3,1,2),mask=(True,True,False))])
    assert n.digest!=m.digest and set(n.point_ids)==set(m.point_ids)
    assert Mesh.decode(n.encode()).fields[0].mask==(True,True,False)
    with pytest.raises(MeshError):Mesh([[0,0],[1,0],[0,1]],[[0,1,2]],"triangle6")
    with pytest.raises(MeshError):Mesh.decode(b'{"schema_version":1}')
    with pytest.raises(MeshError):replace(m,groups=[Group("b","B",2,(999,))])

def test_a3_limits_and_metadata(tmp_path,monkeypatch):
    import importlib
    c=importlib.import_module("aethermesh.contracts")
    p=Project(tmp_path);m=generate(DomainSpec.line(1,2));rev=p.save(m,{},None)
    assert p.load().digest==m.digest and replace(m,groups=()).digest!=m.digest
    monkeypatch.setattr(c,"MAX_POINTS",2)
    with pytest.raises(MeshError,match="budget"):Mesh.decode(m.encode())
    assert p.head==rev
    with pytest.raises(MeshError):p.history(21)

def test_a4_translation_and_islands():
    m=Mesh([[0,0],[1,0],[0,1],[3,0],[4,0],[3,1]],[[0,1,2],[3,4,5]],"tri3")
    assert topology(m)["components"]==2 and topology(m)["euler"]==2
    for scale,offset in ((2.**-20,2.**-10),(2.**20,2.**40)):
        n=replace(m,points=m.points*scale+offset)
        assert np.allclose(cell_measures(n),np.array([.5,.5])*scale**2,rtol=1e-10,atol=0)
        assert topology(n)["components"]==2

def test_b1_exact_named_boundaries_and_spacing():
    for kind in ("tri3","quad4"):
        m=generate(DomainSpec.rectangle(2,1,2,1,kind,origin=(-3,4),x_spacing=[0,.25,2]))
        assert set(m.points[:,0])=={-3,-2.75,-1}
        coordinates={int(i):p for i,p in zip(m.point_ids,m.points)}
        for g in m.groups:
            axis,value={"left":(0,-3),"right":(0,-1),"bottom":(1,4),"top":(1,5)}[g.id]
            assert all(coordinates[i][axis]==value for e in g.members for i in e)
        assert sum(cell_measures(m))==2
    for spec in (DomainSpec.line(1,0),DomainSpec.line(float("inf"),1),DomainSpec.rectangle(1,-1,1,1),DomainSpec.line(1,10**9)):
        with pytest.raises(MeshError):generate(spec)

def test_b2_concave_constraints_and_max_edge():
    s=DomainSpec.polygon([[0,0],[3,0],[3,1],[1,1],[1,3],[0,3]])
    m=generate(DomainSpec(s.kind,{**s.parameters,"max_edge":.8}))
    assert sum(cell_measures(m))==pytest.approx(5)
    assert boundary_manifest(m)["groups"][0]["measure"]==pytest.approx(12)
    assert max(np.linalg.norm(m.points[c[i]]-m.points[c[j]]) for c in m.cells for i,j in ((0,1),(1,2),(2,0)))<=.8
    for h in ([[0,0],[1,0],[1,1]],[[1,1],[3,1],[3,2],[1,2]]):
        with pytest.raises(MeshError):generate(DomainSpec.polygon([[0,0],[3,0],[3,3],[0,3]],[h]))

def test_b3_box_boundary_and_b4_convex_permutation():
    for kind in ("tet4","hex8"):
        m=generate(DomainSpec.box(1,1,1,2,2,2,kind))
        assert set(g.id for g in m.groups)=={"left","right","top","bottom","front","back"}
        assert all(g["measure"]==pytest.approx(1) for g in boundary_manifest(m)["groups"])
        assert min(cell_measures(m))>0 and not topology(m)["orientation_conflicts"]
    pts=[[0,0,0],[1,0,0],[0,1,0],[0,0,1],[.1,.1,.1]]
    m=generate(DomainSpec.convex(pts));n=generate(DomainSpec.convex(pts[::-1]))
    assert m.digest==n.digest and len(m.points)==5 and sum(cell_measures(m))==pytest.approx(1/6)
    with pytest.raises(MeshError):generate(DomainSpec.convex(pts+[pts[0]]))
    with pytest.raises(MeshError):generate(DomainSpec.extrusion(generate(DomainSpec.rectangle(1,1,1,1)),0))

def test_b5_generation_replay(tmp_path):
    from aethermesh.gallery import examples
    from aethermesh.bundles import bundle,replay
    for name in ("line","rectangle-tri","rectangle-quad","annulus","cube-tet","cube-hex","convex-2d","convex-3d"):
        step=examples()[name]["steps"][0]
        p=OperationPlan(step["operation"],parameters=step["parameters"])
        archive=tmp_path/(name+".zip");bundle(p,archive)
        assert replay(archive)["matched"]
        m=execute(p).mesh
        assert set().union(*(set(g.members) for g in m.groups))==set(topology(m)["boundary"])

def test_c1_scale_sliver_empty_and_c2_exact_diagnostics():
    m=Mesh([[0,0],[1,0],[.5,1e-8]],[[0,1,2]],"tri3",groups=[Group("empty","Empty",2,())])
    q=quality(m)
    expected=4*math.sqrt(3)*.5e-8/(1+2*(.25+1e-16))
    assert q["rows"][0]["mean_ratio"]==pytest.approx(expected,rel=1e-10)
    assert q["regions"]["empty"]["count"]==0
    assert quality(replace(m,points=m.points*1e40))["rows"][0]["mean_ratio"]==pytest.approx(expected,rel=1e-10)
    bad=Mesh([[0,0],[1,0],[0,1],[4,4]],[[0,1,2],[0,1,2],[0,2,1],[0,0,1]],"tri3",point_ids=[10,20,30,40],cell_ids=[100,200,300,400])
    r=validate(bad);assert r["status"]!="ok" and not r["solver_ready"]
    assert r["issues"]["isolated_points"]==[40]
    assert 400 in r["issues"]["repeated_vertices"] and 300 in r["issues"]["invalid_cells"]
    assert (100,200) in r["issues"]["duplicate_cells"]
    tet=Mesh([[0,0,0],[1,0,0],[0,1,0],[0,0,1]],[[0,1,2,3]],"tet4")
    shell=extract_surface(tet);a=validate(shell)["surface_orientation"]
    assert a["closed"] and a["consistent"] and a["outward"] and a["signed_enclosed_volume"]==pytest.approx(1/6)
    assert len(validate(Mesh(shell.points,shell.cells[:-1],"tri3"))["surface_orientation"]["open_edges"])==3

def test_c3_c4_d3_categorical_facet_and_affine_transfer():
    for m in (generate(DomainSpec.rectangle(1,1,1,1)),generate(DomainSpec.box(1,1,1,1,1,1))):
        vals=tuple(float(sum(p)) for p in m.points)
        facets=sorted(facet_keys(m.cell_type,m.point_ids[m.cells]))
        m=replace(m,fields=[Field("u","point",vals,semantics="intensive",interpolation="linear"),Field("region","cell",tuple("A" for _ in m.cells),semantics="categorical"),Field("flux","facet",tuple(1.0 for _ in facets),semantics="extensive",interpolation="measure")])
        r=refine(m);n=r.mesh
        assert set(r.parents)==set(n.cell_ids)
        assert {x["id"]:x["measure"] for x in boundary_manifest(m)["groups"]}==pytest.approx({x["id"]:x["measure"] for x in boundary_manifest(n)["groups"]})
        fs={f.name:f for f in n.fields};assert set(fs["region"].values)=={"A"}
        assert np.allclose(fs["u"].values,n.points.sum(axis=1))
        assert sum(x for x,ok in zip(fs["flux"].values,fs["flux"].mask) if ok)==pytest.approx(len(facets))
        c=compare(m,n,parents=r.parents)
        assert set(c["children_per_parent"].values())=={4 if m.cell_type=="tri3" else 8}
    with pytest.raises(MeshError):refine(generate(DomainSpec.box(1,1,1,1,1,1,"hex8")))

def test_c5_weld_conflict_and_smoothing_feature():
    m=Mesh([[0,0],[1,0],[0,1],[.001,0],[1,-1],[0,-1]],[[0,1,2],[3,5,4]],"tri3",fields=[Field("x","point",(1,0,0,2,0,0))])
    with pytest.raises(MeshError,match="weld field conflict"):repair_preview(m,weld_distance=.01)
    m=generate(DomainSpec.rectangle(1,1,2,2));p=m.points.copy();p[4]+=[.2,.1]
    m=replace(m,points=p,groups=m.groups+(Group("feature","fixed",0,(4,)),))
    n=smooth(m,.9,5);assert np.array_equal(n.points,m.points) and np.array_equal(n.cells,m.cells)

def test_d1_d2_native_parser_rejections_and_surface(tmp_path):
    from aethermesh.exchange import _validate_vtu
    shell=extract_surface(generate(DomainSpec.box(1,1,1,1,1,1)))
    p=tmp_path/"surface.vtu";write_mesh(shell,p);assert read_mesh(p).digest==shell.digest
    raw=p.read_bytes()
    with pytest.raises(MeshError):_validate_vtu(raw.replace(b'NumberOfPoints="8"',b'NumberOfPoints="9"'))
    with pytest.raises(MeshError):_validate_vtu(raw.replace(b'<VTKFile ',b'<VTKFile compressor="bad" '))
    stl=tmp_path/"shell.stl";write_mesh(shell,stl);(tmp_path/"shell.stl.aether.json").unlink()
    n=read_mesh(stl,unit="m",stl_vertex_policy="exact")
    assert sum(cell_measures(n))==pytest.approx(6) and validate(n)["surface_orientation"]["outward"]
    with pytest.raises(MeshError):write_mesh(generate(DomainSpec.box(1,1,1,1,1,1)),tmp_path/"volume.stl")
    assert not (tmp_path/"volume.stl").exists()

def test_d2_independent_msh41(tmp_path):
    p=tmp_path/"independent.msh"
    p.write_text("""$MeshFormat
4.1 0 8
$EndMeshFormat
$PhysicalNames
2
1 17 "wall"
2 23 "domain"
$EndPhysicalNames
$Entities
0 1 1 0
1 0 0 0 1 0 0 1 17 0
1 0 0 0 1 1 0 1 23 0
$EndEntities
$Nodes
1 3 10 30
2 1 0 3
10
20
30
0 0 0
1 0 0
0 1 0
$EndNodes
$Elements
2 2 101 102
1 1 1 1
101 10 20
2 1 2 1
102 10 20 30
$EndElements
""")
    m=read_mesh(p,unit="m",coordinate_dimension=2)
    assert {g.id:g.dimension for g in m.groups}=={"gmsh:1:17":1,"gmsh:2:23":2}
    assert list(m.cell_ids)==[102] and sum(cell_measures(m))==.5

def test_d4_d5_independent_neutral_consumer(tmp_path):
    m=generate(DomainSpec.rectangle(1,1,1,1))
    m=replace(m,fields=[Field("u","point",tuple(float(2*x-3*y+1) for x,y in m.points),semantics="intensive",interpolation="linear")])
    n=refine(m).mesh
    assert affine_field_study(n,[2,-3],1,"u")["max_abs_error"]==0
    mesh=tmp_path/"mesh.mesh";mesh.write_bytes(n.encode())
    boundary=tmp_path/"boundary.json";boundary.write_text(json.dumps(boundary_manifest(n)))
    script=Path(__file__).resolve().parents[1]/"examples/neutral_consumer.py"
    if not script.exists():pytest.fail("standalone neutral consumer absent")
    p=subprocess.run([sys.executable,str(script),str(mesh),str(boundary)],capture_output=True,text=True,check=True)
    assert json.loads(p.stdout)["mesh_hash"]==n.digest

def test_f1_regenerate_from_export(tmp_path):
    from aethermesh.reports import report,regenerate_plots
    m=generate(DomainSpec.rectangle(1,1,1,1))
    report(m,tmp_path/"original")
    r=regenerate_plots(tmp_path/"original/report.json",tmp_path/"regenerated")
    assert r["mesh_hash"]==m.digest and len(r["artifacts"])==4
    assert (tmp_path/"regenerated/mesh.png").read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"

def test_a5_failed_import_raw_preserved(tmp_path):
    import base64,hashlib,time
    from aethermesh.jobs import JobManager
    raw=b'not a canonical mesh'
    p=Project(tmp_path);m=generate(DomainSpec.line(1,1));head=p.save(m,{},None)
    jm=JobManager(p)
    try:
        job=jm.submit(OperationPlan("import",parameters={"format":"canonical","raw":base64.b64encode(raw).decode()},expected_revision=head),head)
        for _ in range(400):
            j=jm.get(job)
            if j["state"] not in ("queued","running"):break
            time.sleep(.01)
        assert j["state"]=="failed" and p.head==head
        assert p.get(hashlib.sha256(raw).hexdigest())==raw
    finally:jm.close()

def test_b5_extrusion_replay(tmp_path):
    from aethermesh.bundles import bundle,replay
    p=DomainSpec.extrusion(generate(DomainSpec.polygon([[0,0],[4,0],[4,4],[0,4]],[[[1,1],[1,3],[3,3],[3,1]]])),2)
    op=OperationPlan("generate",parameters={"kind":p.kind,"parameters":p.parameters,"unit":p.unit,"cell_type":p.cell_type})
    target=tmp_path/"extrusion.zip";bundle(op,target)
    assert replay(target)["matched"] and sum(cell_measures(execute(op).mesh))==pytest.approx(24)

def test_c4_permuted_input_stable_midpoint_geometry():
    m=generate(DomainSpec.box(1,1,1,1,1,1))
    n=replace(m,cells=m.cells[::-1],cell_ids=m.cell_ids[::-1])
    a,b=refine(m),refine(n)
    assert a.midpoint_parents==b.midpoint_parents
    def geometry(r):
        return sorted(tuple(sorted(map(int,c))) for c in r.mesh.point_ids[r.mesh.cells])
    assert geometry(a)==geometry(b)
    assert min(cell_measures(b.mesh))>0 and sum(cell_measures(b.mesh))==pytest.approx(1)

def test_d4_invalid_comparison_visible():
    m=Mesh([[0,0],[1,0],[0,1]],[[0,1,2]],"tri3")
    n=replace(m,cells=[[0,2,1]])
    r=compare(m,n)
    assert r["validation_before"]=="ok" and r["validation_after"]!="ok" and r["invalid_after"]==[0]

def test_f2_interrupted_bundle_preserves_archive(tmp_path,monkeypatch):
    from aethermesh.bundles import bundle,replay
    p=OperationPlan("generate",parameters={"kind":"line","cell_type":"line2","parameters":{"length":1,"n":1}})
    target=tmp_path/"stable.zip";bundle(p,target);before=target.read_bytes()
    monkeypatch.setattr("aethermesh.bundles.atomic_write",lambda *a:(_ for _ in ()).throw(OSError("injected interrupted publication")))
    with pytest.raises(OSError):bundle(p,target)
    assert target.read_bytes()==before and replay(target)["matched"]

def test_a5_nonsemantic_execution_provenance(tmp_path):
    import zipfile
    from aethermesh.bundles import bundle,replay
    m=generate(DomainSpec.line(1,2))
    p=OperationPlan("measure",m.digest);a=execute(p,m);b=execute(p,m)
    assert a.signature==b.signature and a.output_hash==b.output_hash and a.to_dict()==b.to_dict()
    assert a.execution["elapsed_seconds"]>=0
    assert a.execution["contract"]["backend"]=="aethermesh-core-v1"
    assert a.execution["dependencies"]["numpy"]["version"]
    target=tmp_path/"provenance.zip";bundle(p,target,m)
    with zipfile.ZipFile(target) as z:
        evidence=json.loads(z.read("execution.json"))
        assert evidence["contract"]==p.execution_contract()
        assert evidence["dependencies"]["shapely"]["geos"]
    assert replay(target)["matched"]
