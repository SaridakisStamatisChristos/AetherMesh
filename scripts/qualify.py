"""Native installed-wheel qualification, not an automatic requirements certification."""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence"
OUT.mkdir(exist_ok=True)
VENV = ROOT / ".qualification-venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WHEELHOUSE = ROOT / "wheelhouse"
def run(args, cwd=ROOT, capture=None, env=None):
    env = dict(os.environ if env is None else env, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    cmd = [str(x) for x in args]
    print("COMMAND", json.dumps(cmd), "CWD", str(cwd), flush=True)
    with (OUT / "commands.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"argv":cmd,"cwd":str(cwd)})+"\n")
    if capture:
        r = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        (OUT / capture).write_text(r.stdout, encoding="utf-8")
        if capture == "dependency-inventory.json" and r.returncode == 0:
            print("Dependency inventory captured:", len(r.stdout), "characters", flush=True)
        else:
            print(r.stdout, flush=True)
        r.check_returncode()
    else:
        subprocess.run(cmd, cwd=cwd, env=env, check=True)
def acquire():
    wheel, = sorted((ROOT / "dist").glob("*.whl"))
    run([sys.executable,"-m","pip","download","--only-binary=:all:","--dest",WHEELHOUSE,wheel,"pytest","playwright"])
    run([sys.executable,"-m","venv",VENV])
    run([PY,"-m","pip","install","--no-index","--find-links",WHEELHOUSE,"aethermesh","pytest","playwright"])
    run([PY,"-m","playwright","install","chromium"])
def test():
    env = dict(os.environ, AETHER_REQUIRE_BROWSER="1", AETHER_REQUIRE_OFFLINE="1", AETHER_EVIDENCE_DIR=str(OUT), PYTHONPATH="")
    with tempfile.TemporaryDirectory(prefix="aethermesh-qualification-") as work:
        work = Path(work)
        shutil.copytree(ROOT / "tests", work / "tests")
        shutil.copytree(ROOT / "examples", work / "examples")
        run([PY,"-m","pip","check"],work,"pip-check.txt",env)
        run([PY,"-m","pip","freeze"],work,"dependencies.txt",env)
        run([PY,"-m","pip","inspect"],work,"dependency-inventory.json",env)
        run([PY,"-c","import importlib.metadata as m; assert all(not d.metadata[\"Name\"].lower().startswith(\"aether\") or d.metadata[\"Name\"].lower()==\"aethermesh\" for d in m.distributions())"],work,"independence.txt",env)
        run([PY,"-c","import aethermesh, pathlib, sys; p=pathlib.Path(aethermesh.__file__).resolve(); print(p); assert pathlib.Path(sys.prefix).resolve() in p.parents"],work,"installed-path.txt",env)
        run([PY,"-m","aethermesh.cli","doctor","--json"],work,"doctor.json",env)
        run([PY,"-m","pytest","-q","tests","--junitxml="+str(OUT/"junit.xml")],work,"pytest.txt",env)
        run([PY,"-m","pytest","-q","tests/test_adversarial.py","tests/test_integrity_gates.py","tests/test_acceptance_anchors.py","tests/test_qualification_counterexamples.py","--junitxml="+str(OUT/"independent-junit.xml")],work,"independent.txt",env)
def performance():
    with tempfile.TemporaryDirectory(prefix="aethermesh-performance-") as work:
        run([PY,ROOT/"scripts/graphics.py",OUT/"graphics"],work,"graphics-log.txt")
        run([PY,ROOT/"scripts/benchmark.py","--output",OUT/"benchmark.json"],work,"benchmark-log.txt",dict(os.environ,AETHER_REFERENCE_PROFILE="1"))
    data=json.loads((OUT/"benchmark.json").read_text())
    misses=[r["name"] for r in data["workloads"] if not r["target_met"]]
    print("HOSTED RUNNER TARGET MISSES", misses)
    if misses: raise SystemExit("Hosted benchmark target missed: "+", ".join(misses))
def manifest():
    files = sorted([*OUT.rglob("*"),*(ROOT/"dist").glob("*.whl")])
    entries=[{"path":str(p.relative_to(ROOT)).replace(os.sep,"/"),"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bytes":p.stat().st_size} for p in files if p.is_file() and p!=OUT/"manifest.json"]
    data={"source_sha":os.environ.get("GITHUB_SHA"),"run_id":os.environ.get("GITHUB_RUN_ID"),"os":platform.platform(),"python":sys.version,"cpu":platform.processor(),"logical_cores":os.cpu_count(),"limitations":["Hosted runner, not declared physical reference machine","Browser request interception is not OS-level air-gap isolation","Passing CI does not imply all acceptance anchors verified"],"files":entries}
    (OUT/"manifest.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    for item in entries:
        print("EVIDENCE_HASH",item["path"],item["sha256"],item["bytes"],flush=True)
    if os.name!="nt" and sys.version_info[:2]==(3,11):
        import base64
        for name in ("graphics/annulus/mesh.svg","graphics/annulus/histogram.svg","graphics/tetra/mesh.svg","workbench-1280.png","benchmark.json"):
            p=OUT/name
            if not p.is_file():continue
            raw=base64.b64encode(p.read_bytes()).decode()
            for i in range(0,len(raw),4096):print("AETHER_B64",name,i,raw[i:i+4096],flush=True)
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    {"acquire":acquire,"test":test,"performance":performance,"manifest":manifest}[sys.argv[1]]()
