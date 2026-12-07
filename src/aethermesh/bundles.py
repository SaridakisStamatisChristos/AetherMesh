"""Bounded research archives with explicit replay outcomes; never extract paths."""
import hashlib,io,zipfile,stat,shutil,base64,platform,sys,subprocess,tempfile
from pathlib import Path
from .contracts import Mesh, MeshError, MAX_BYTES, MAX_POINTS, MAX_CELLS, json_bytes, strict_json, require
from .projects import atomic_write,bounded_read
from .operations import OperationPlan,execute
from .registry import doctor

def _sha(data):return hashlib.sha256(data).hexdigest()
def _versions():return doctor()["dependencies"]
def _entry(name,raw,z):
    i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.external_attr=0o100644<<16
    z.writestr(i,raw,compress_type=zipfile.ZIP_DEFLATED)
def bundle(plan,path,mesh=None):
    r=execute(plan,mesh)
    entries={"plan.json":json_bytes(plan.to_dict()),"result.json":json_bytes(r.to_dict()),"execution.json":json_bytes(r.execution)}
    if mesh is not None:entries["input.mesh"]=mesh.encode()
    if r.mesh is not None:entries["output.mesh"]=r.mesh.encode()
    if plan.operation=="import":
        for key in ("raw","sidecar"):
            if plan.parameters.get(key):entries["import-"+key+".bin"]=base64.b64decode(plan.parameters[key],validate=True)
    m={"schema":1,"environment":{"python":platform.python_version(),"implementation":platform.python_implementation(),"platform":platform.platform()},"dependencies":_versions(),"budgets":dict(plan.budgets),"seed":plan.seed,"lineage":plan.expected_revision,
       "files":{k:{"sha256":_sha(v),"bytes":len(v)} for k,v in entries.items()}}
    entries["manifest.json"]=json_bytes(m)
    require(sum(map(len,entries.values()))<=MAX_BYTES,"bundle exceeds logical budget","resource_limit")
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for name,raw in sorted(entries.items()):_entry(name,raw,z)
    atomic_write(path,b.getvalue());return m
def load_bundle(path):
    try:
        with zipfile.ZipFile(io.BytesIO(bounded_read(path))) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            allowed={"manifest.json","plan.json","result.json","input.mesh","output.mesh","import-raw.bin","import-sidecar.bin","execution.json"}
            require(len(names)==len(set(names)) and set(names)<=allowed and {"manifest.json","plan.json","result.json"}<=set(names),"unexpected, duplicate or missing archive members")
            require(all(not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16) and not i.flag_bits&1 for i in infos),"unsafe archive member")
            require(sum(i.file_size for i in infos)<=MAX_BYTES,"archive logical budget exceeded","resource_limit")
            entries={i.filename:z.read(i) for i in infos}
        m=strict_json(entries.pop("manifest.json"))
        require(isinstance(m,dict) and {"schema","dependencies","budgets","seed","lineage","files"}<=set(m)<={"schema","dependencies","budgets","seed","lineage","files","environment"},"invalid research manifest")
        require(m["schema"]==1,"unsupported research schema","unsupported")
        require(set(m["files"])==set(entries),"manifest entries mismatch")
        for k,v in entries.items():require(m["files"][k]=={"sha256":_sha(v),"bytes":len(v)},"archive artifact integrity failure","io_failure")
        plan=OperationPlan(**strict_json(entries["plan.json"]))
        if "environment" in m:
            require(m["budgets"]==plan.budgets and m["seed"]==plan.seed and m["lineage"]==plan.expected_revision,"manifest/plan provenance mismatch","io_failure")
        for key in ("raw","sidecar"):
            name="import-"+key+".bin"
            if name in entries or "environment" in m and plan.operation=="import" and plan.parameters.get(key):
                require(plan.operation=="import" and name in entries and base64.b64decode(plan.parameters[key],validate=True)==entries[name],"raw import evidence mismatch","io_failure")
        if "execution.json" in entries:
            evidence=strict_json(entries["execution.json"])
            require(evidence["contract"]==plan.execution_contract() and evidence["dependencies"]==m["dependencies"],"execution provenance mismatch","io_failure")
            require(type(evidence["elapsed_seconds"]) in (int,float) and evidence["elapsed_seconds"]>=0,"invalid execution timing","io_failure")
        result=strict_json(entries["result.json"])
        mesh=Mesh.decode(entries["input.mesh"]) if "input.mesh" in entries else None
        require(plan.input_hash==(mesh.digest if mesh is not None else None),"archive input mismatch")
        if "output.mesh" in entries:require(Mesh.decode(entries["output.mesh"]).digest==result["output_hash"],"archive output mismatch")
        elif "environment" in m:require(result["output_hash"]==_sha(json_bytes(result["metrics"])),"missing output mesh or metric hash mismatch","io_failure")
        require(result["signature"]==plan.signature(),"archive plan mismatch")
        return m,plan,mesh,result
    except MeshError:raise
    except (zipfile.BadZipFile,RuntimeError,KeyError,TypeError,ValueError) as exc:raise MeshError("invalid research archive: "+str(exc)) from exc
def replay(path):
    manifest,plan,mesh,expected=load_bundle(path)
    actual=execute(plan,mesh).to_dict()
    same=manifest["dependencies"]==_versions()
    # JSON object keys are strings; compare both results in the same JSON domain.
    match=json_bytes(strict_json(json_bytes(actual)))==json_bytes(expected)
    return {"status":"ok" if match else "conflict","matched":match,"same_dependencies":same,"expected":expected,"actual":actual,
            "diagnostics":[] if match else ["Replay result differs; backend versions may affect numerical or ordering results."]}
def animation_capability():
    executable=shutil.which("ffmpeg")
    return {"available":bool(executable),"executable":executable,"status":"ok" if executable else "unsupported"}

def animate_refinement(mesh,path,levels=2,fps=2):
    """Bounded, opt-in MP4: one deterministic view per refinement level."""
    from .refine import refine
    from .visualization import view_data
    from .reports import _figure
    require(type(levels) is int and 1<=levels<=4 and type(fps) is int and 1<=fps<=12,"invalid animation settings")
    capability=animation_capability()
    require(capability["available"],"FFmpeg unavailable","unsupported")
    path=Path(path);require(path.suffix.lower()==".mp4","animation output must be MP4")
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);current=mesh;hashes=[]
        for i in range(levels+1):
            hashes.append(current.digest)
            (d/f"frame-{i:03d}.png").write_bytes(_figure(view_data(current),False,"png"))
            if i<levels:current=refine(current).mesh
        output=d/"result.mp4"
        args=[capability["executable"],"-nostdin","-v","error","-y","-framerate",str(fps),"-i",str(d/"frame-%03d.png"),"-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2","-c:v","libx264","-pix_fmt","yuv420p",str(output)]
        try:subprocess.run(args,check=True,timeout=120,capture_output=True)
        except (OSError,subprocess.SubprocessError) as exc:raise MeshError("FFmpeg encoding failed: "+str(exc),"io_failure") from exc
        raw=bounded_read(output);atomic_write(path,raw)
    return {"status":"ok","frames":len(hashes),"mesh_hashes":hashes,"fps":fps,"sha256":_sha(raw),"scope":"visualization only; no scientific data inferred from video"}
