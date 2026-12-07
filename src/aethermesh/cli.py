import argparse
import json
from .registry import doctor, capabilities

def main(argv=None):
    parser = argparse.ArgumentParser(prog="aethermesh")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "capabilities"):
        p = sub.add_parser(name)
        p.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = doctor() if args.command == "doctor" else capabilities()
    print(json.dumps(result, indent=2, allow_nan=False))
    return 3 if result.get("status") == "unsupported" else 0

if __name__ == "__main__":
    raise SystemExit(main())
