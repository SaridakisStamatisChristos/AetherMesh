import argparse,json,base64
from .registry import doctor,capabilities
from .contracts import Mesh,MeshError,strict_json,json_bytes
from .projects import bounded_read,atomic_write
from .operations import OperationPlan,execute
from .exchange import read_mesh,write_mesh
from .reports import report
from .bundles import bundle,replay,animate_refinement
CODES={"ok":0,"invalid_input":2,"unsupported":3,"quality_rejected":4,"topology_failure":4,"numerical_failure":4,"resource_limit":5,"cancelled":5,"io_failure":6,"conflict":6}
def main(argv=None):
    p=argparse.ArgumentParser(prog="aethermesh");sub=p.add_subparsers(dest="command",required=True)
    for name in ("doctor","capabilities","topology","measure","validate","quality","boundary","generate","refine","convert","compare","report","bundle","replay","animate","serve","execute"):
        s=sub.add_parser(name);s.add_argument("--json",action="store_true")
        if name in ("topology","measure","validate","quality","boundary","refine","convert","compare","report","animate"):s.add_argument("mesh")
        if name in ("generate","execute","bundle"):s.add_argument("plan")
        if name in ("generate","refine","execute","quality","boundary","compare"):s.add_argument("--output",required=name in ("generate","refine"))
        if name=="refine":
            s.add_argument("--strategy",choices=["uniform","marked"],default="uniform");s.add_argument("--levels",type=int,default=1);s.add_argument("--marked",type=int,nargs="+")
        if name=="convert":
            s.add_argument("output");s.add_argument("--unit");s.add_argument("--format");s.add_argument("--loss-policy",choices=["reject","sidecar","allow"],default="reject")
        if name=="compare":s.add_argument("other");s.add_argument("--convert-units",action="store_true")
        if name=="report":s.add_argument("directory")
        if name=="bundle":s.add_argument("output");s.add_argument("--mesh")
        if name=="execute":s.add_argument("--mesh")
        if name=="replay":s.add_argument("archive")
        if name=="animate":s.add_argument("output");s.add_argument("--levels",type=int,default=2);s.add_argument("--fps",type=int,default=2)
        if name=="serve":s.add_argument("project",nargs="?",default="aethermesh-project");s.add_argument("--host",default="127.0.0.1");s.add_argument("--port",type=int,default=8765)
    a=p.parse_args(argv);name=a.command
    try:
        if name=="doctor":result=doctor()
        elif name=="capabilities":result=capabilities()
        elif name=="serve":
            from .workbench import serve
            serve(a.project,a.host,a.port);return 0
        elif name=="replay":result=replay(a.archive)
        elif name=="animate":result=animate_refinement(Mesh.decode(bounded_read(a.mesh)),a.output,a.levels,a.fps)
        elif name=="convert":result={"status":"ok",**write_mesh(read_mesh(a.mesh,unit=a.unit),a.output,a.loss_policy,a.format)}
        elif name=="report":result=report(Mesh.decode(bounded_read(a.mesh)),a.directory)
        elif name in ("bundle","execute"):
            plan=OperationPlan(**strict_json(bounded_read(a.plan)));mesh=Mesh.decode(bounded_read(a.mesh)) if a.mesh else None
            if name=="bundle":result={"status":"ok","manifest":bundle(plan,a.output,mesh)}
            else:
                r=execute(plan,mesh);result=r.to_dict(include_execution=True)
                if a.output and r.status=="ok" and r.mesh is not None:atomic_write(a.output,r.mesh.encode())
        else:
            mesh=None if name=="generate" else Mesh.decode(bounded_read(a.mesh))
            params=strict_json(bounded_read(a.plan)) if name=="generate" else {"levels":a.levels,"strategy":a.strategy,**({"marked":a.marked} if a.marked else {})} if name=="refine" else {"other":Mesh.decode(bounded_read(a.other)).to_dict(),"convert":a.convert_units} if name=="compare" else {}
            r=execute(OperationPlan(name,mesh.digest if mesh is not None else None,params),mesh);result=r.to_dict(include_execution=True)
            if getattr(a,"output",None) and r.status=="ok":atomic_write(a.output,r.mesh.encode() if r.mesh is not None else json_bytes(result))
    except MeshError as exc:result={"status":exc.status,"diagnostics":[str(exc)]}
    except (ValueError,TypeError,KeyError) as exc:result={"status":"invalid_input","diagnostics":[str(exc)]}
    except OSError as exc:result={"status":"io_failure","diagnostics":[str(exc)]}
    print(json.dumps(result,indent=2,allow_nan=False));return CODES.get(result.get("status","ok"),4)
if __name__=="__main__":raise SystemExit(main())
