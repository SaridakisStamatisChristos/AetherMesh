"""Release gate: verify four actual native manifests, test totals and benchmark targets."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "release-evidence"
OUT = ROOT / "release-assets"
OUT.mkdir(exist_ok=True)
SHA = os.environ["GITHUB_SHA"]
RUN = os.environ["GITHUB_RUN_ID"]
TAG = "v0.1.0"
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def junit(path, minimum):
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    total = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get(k, 0)) for s in suites for k in ("failures", "errors", "skipped"))
    assert total >= minimum and failures == 0, (path, total, failures)
    return total
def main():
    ledger = json.loads((ROOT / "docs/evidence/requirements.json").read_text())
    assert sum(r["status"] == "VERIFIED" for r in ledger if len(r["id"]) == 2 and r["id"][0] in "ABCDEF") == 30
    approval = json.loads((ROOT / "docs/evidence/reference-profile-approval.json").read_text())
    assert approval["decision"] == "ACCEPTED"
    lanes = {}
    for os_name in ("ubuntu-latest", "windows-latest"):
        for py in ("3.11", "3.12"):
            name = f"qualification-{os_name}-py{py}"
            folder = SRC / name
            manifest = json.loads((folder / "evidence/manifest.json").read_text())
            assert manifest["source_sha"] == SHA and str(manifest["run_id"]) == RUN
            expected = set()
            for item in manifest["files"]:
                p = (folder / item["path"]).resolve()
                assert p.is_relative_to(folder.resolve()) and p.is_file()
                assert p.stat().st_size == item["bytes"] and sha(p) == item["sha256"]
                expected.add(p)
            found = {p.resolve() for p in folder.rglob("*") if p.is_file() and p != folder / "evidence/manifest.json"}
            assert found == expected, (name, found ^ expected)
            wheel, = (folder / "dist").glob("aethermesh-0.1.0-*.whl")
            with zipfile.ZipFile(wheel) as z:
                metadata, = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
                assert "Version: 0.1.0\n" in z.read(metadata).decode("utf-8").replace("\r\n", "\n")
            tests = junit(folder / "evidence/junit.xml", 101)
            critical = junit(folder / "evidence/independent-junit.xml", 34)
            for image in ("workbench-1280.png", "workbench-1920.png"):
                assert (folder / "evidence" / image).is_file()
            lanes[name] = {"tests":tests,"independent_reruns":critical,"wheel_sha256":sha(wheel),"manifest_sha256":sha(folder/"evidence/manifest.json")}
            if os_name == "ubuntu-latest" and py == "3.11":
                bench = json.loads((folder / "evidence/benchmark.json").read_text())
                assert len(bench["workloads"]) == 7 and bench["reference_profile_requested"]
                for row in bench["workloads"]:
                    assert row["target_met"] and row["median"] <= 10 and row["peak_rss_bytes"] <= 1024**3
                    assert row["reference_profile"]["logical_cpu_affinity"] == 4 and row["reference_profile"]["address_space_limit_bytes"] == 8*1024**3
                shutil.copyfile(wheel, OUT / wheel.name)
                shutil.copyfile(folder / "evidence/benchmark.json", OUT / "benchmark.json")
            with zipfile.ZipFile(OUT / (name+".zip"), "w", compression=zipfile.ZIP_DEFLATED) as z:
                for p in sorted(folder.rglob("*")):
                    if p.is_file(): z.write(p,p.relative_to(folder).as_posix())
    result = {"tag":TAG,"source_sha":SHA,"run_id":RUN,"run_url":f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{RUN}","gates_verified":30,"native":lanes,"benchmarks_passed":7,"reference_profile":"owner-approved constrained hosted, not physical hardware"}
    (OUT/"release-evidence.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    (OUT/"SHA256SUMS.txt").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(OUT.iterdir()) if p.is_file()),encoding="utf-8")
    notes=(ROOT/"docs/RELEASE_NOTES.md").read_text(encoding="utf-8")
    notes += f"\n## Exact release evidence\n\nSource: `{SHA}`\n\n[Native qualification run]({result['run_url']})\n\n"
    notes += "\n".join(f"- {name}: {r['tests']} tests, {r['independent_reruns']} independent reruns, zero skips or failures." for name,r in lanes.items())
    notes += "\n\nAll seven reference-profile benchmarks passed. The wheel, four native qualification archives, benchmark and SHA-256 manifest are attached.\n"
    (ROOT/"release-notes-generated.md").write_text(notes,encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
