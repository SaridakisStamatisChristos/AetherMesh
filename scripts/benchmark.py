"""Equivalent-workload benchmark. Raw repeats, median/range, process peak RSS."""
import argparse,json,os,platform,statistics,subprocess,sys,tempfile,time
from pathlib import Path
from aethermesh import DomainSpec,generate,topology,quality,refine,read_mesh,write_mesh,report,doctor
def setup(name):
    if name=="quad100":return lambda:generate(DomainSpec.rectangle(1,1,100,100,"quad4"))
    if name=="tri100":return lambda:generate(DomainSpec.rectangle(1,1,100,100))
    if name=="tet20":return lambda:generate(DomainSpec.box(1,1,1,20,20,20))
    if name=="topology_quality100k":
        m=generate(DomainSpec.rectangle(1,1,250,200))
        return lambda:(topology(m),quality(m))
    if name=="refine10k":
        m=generate(DomainSpec.rectangle(1,1,100,50))
        return lambda:refine(m)
    if name=="vtu_roundtrip":
        m=generate(DomainSpec.rectangle(1,1,100,100))
        def run():
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"mesh.vtu";write_mesh(m,p,"sidecar")
                assert read_mesh(p).digest==m.digest
        return run
    if name=="report":
        m=generate(DomainSpec.rectangle(1,1,20,20))
        def run():
            with tempfile.TemporaryDirectory() as d:report(m,d)
        return run
    raise ValueError(name)
def worker(name):
    fn=setup(name);fn();times=[]
    for _ in range(3):
        t=time.perf_counter();fn();times.append(time.perf_counter()-t)
    if sys.platform=="win32":
        import ctypes
        class Counters(ctypes.Structure):
            _fields_=[("cb",ctypes.c_ulong),("PageFaultCount",ctypes.c_ulong)]+[(s,ctypes.c_size_t) for s in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]
        x=Counters();x.cb=ctypes.sizeof(x)
        ctypes.windll.kernel32.GetCurrentProcess.restype=ctypes.c_void_p
        assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()),ctypes.byref(x),x.cb)
        rss=x.PeakWorkingSetSize
    else:
        import resource
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1024 if sys.platform!="darwin" else 1)
    return {"name":name,"warmups":1,"seconds":times,"median":statistics.median(times),"min":min(times),"max":max(times),"peak_rss_bytes":rss,"target_met":statistics.median(times)<=10 and rss<=1024**3}
def hardware():
    info={"machine":platform.machine(),"cpu":platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER","unknown"),"logical_cpu_count":os.cpu_count(),"memory_bytes":None,"cpu_affinity_count":None}
    if sys.platform=="linux":
        try:
            info["cpu"]=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name"))
            info["memory_bytes"]=int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemTotal:")))*1024
            info["cpu_affinity_count"]=len(os.sched_getaffinity(0))
        except (OSError,ValueError,StopIteration,AttributeError):pass
    return info
def main():
    p=argparse.ArgumentParser();p.add_argument("--worker");p.add_argument("--output",default="benchmark.json");a=p.parse_args()
    if a.worker:print(json.dumps(worker(a.worker)));return
    names=["quad100","tri100","tet20","topology_quality100k","refine10k","vtu_roundtrip","report"]
    results=[]
    for name in names:
        r=json.loads(subprocess.check_output([sys.executable,__file__,"--worker",name],text=True));results.append(r);print(json.dumps(r),flush=True)
    data={"platform":platform.platform(),"hardware":hardware(),"python":sys.version,"dependencies":doctor()["dependencies"],"rss_caveat":"whole subprocess peak, includes setup, Python and native allocations; hosted runner, not physical reference hardware","workloads":results}
    Path(a.output).write_text(json.dumps(data,indent=2),encoding="utf-8")
if __name__=="__main__":main()
