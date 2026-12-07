import argparse
import json
from .registry import doctor, capabilities
from .contracts import Mesh, MeshError
from .projects import bounded_read
from .operations import OperationPlan, execute

CODES={"ok":0,"invalid_input":2,"unsupported":3,"quality_rejected":4,"topology_failure":4,"numerical_failure":4,
       "resource_limit":5,"cancelled":5,"io_failure":6,"conflict":6}

def main(argv=None):
    parser=argparse.ArgumentParser(prog="aethermesh")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("doctor","capabilities","topology","measure"):
        p=sub.add_parser(name); p.add_argument("--json",action="store_true")
        if name in ("topology","measure"): p.add_argument("mesh")
    args=parser.parse_args(argv)
    try:
        if args.command=="doctor": result=doctor()
        elif args.command=="capabilities": result=capabilities()
        else:
            mesh=Mesh.decode(bounded_read(args.mesh))
            r=execute(OperationPlan(args.command,mesh.digest),mesh)
            result={"status":r.status,"metrics":r.metrics,"diagnostics":r.diagnostics,"signature":r.signature,"output_hash":r.output_hash}
    except MeshError as exc: result={"status":exc.status,"diagnostics":[str(exc)]}
    except OSError as exc: result={"status":"io_failure","diagnostics":[str(exc)]}
    print(json.dumps(result,indent=2,allow_nan=False))
    return CODES.get(result.get("status","ok"),4)

if __name__=="__main__":
    raise SystemExit(main())
