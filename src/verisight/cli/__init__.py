"""Machine-readable CLI; same audit service and version store as HTTP."""

import argparse
import json
from pathlib import Path

from verisight.audit import AuditService
from verisight.audit.report import html_report
from verisight.compiler import build, parse, versions
from verisight.util import atomic_write, read_json, write_json
from verisight.versioning import Store


def parser():
    p = argparse.ArgumentParser(prog="verisight")
    p.add_argument("--json", action="store_true", help="machine-readable output (also default)")
    commands = p.add_subparsers(dest="command", required=True)
    rules = commands.add_parser("rules").add_subparsers(dest="action", required=True)
    for action in ("validate", "build"):
        rp = rules.add_parser(action)
        rp.add_argument("source", type=Path)
        if action == "build":
            rp.add_argument("--out", type=Path, required=True)
    audit = commands.add_parser("audit").add_subparsers(dest="action", required=True)
    run = audit.add_parser("run")
    run.add_argument("--task", type=Path, required=True)
    run.add_argument("--artifacts", type=Path, required=True)
    run.add_argument("--material-root", type=Path)
    run.add_argument("--product", type=Path)
    run.add_argument("--facts", type=Path)
    run.add_argument("--out", type=Path, required=True)
    explain = audit.add_parser("explain")
    explain.add_argument("--result", type=Path, required=True)
    explain.add_argument("--format", choices=["html", "json"], default="html")
    explain.add_argument("--out", type=Path, required=True)
    version = commands.add_parser("version").add_subparsers(dest="action", required=True)
    for action in ("list", "regress", "activate", "rollback"):
        vp = version.add_parser(action)
        vp.add_argument("--data", type=Path, required=True)
        vp.add_argument("--ruleset", required=True)
        if action in ("regress", "activate"):
            vp.add_argument("--version", required=True)
        if action == "regress":
            vp.add_argument("--suite", type=Path, required=True)
            vp.add_argument("--threshold", type=float, default=1.0)
            vp.add_argument("--baseline-version")
    serve = commands.add_parser("serve")
    serve.add_argument("--data", type=Path, default=Path(".verisight"))
    serve.add_argument("--port", type=int, default=8765)
    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("--result", type=Path, required=True)
    evaluate.add_argument("--truth", type=Path)
    evaluate.add_argument("--out", type=Path, required=True)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        code = 0
        if args.command == "rules":
            source = args.source.read_bytes()
            output = (
                parse(source).model_dump(mode="json")
                if args.action == "validate"
                else build(source, args.out)
            )
        elif args.command == "audit":
            if args.action == "run":
                task = read_json(args.task)
                if args.product:
                    task["product"] = read_json(args.product)
                if args.facts:
                    task["facts"] = read_json(args.facts)
                output = AuditService(args.artifacts, args.material_root or args.task.parent).run(task)
                write_json(args.out, output)
                code = (
                    3
                    if output["execution_status"] == "error"
                    else {"pass": 0, "reject": 1, "ambiguous": 2}[output["label"]]
                )
            else:
                output = read_json(args.result)
                atomic_write(
                    args.out,
                    html_report(output).encode()
                    if args.format == "html"
                    else json.dumps(output, ensure_ascii=False, allow_nan=False).encode(),
                )
                output = {"exported": args.out.name, "format": args.format}
        elif args.command == "version":
            store = Store(args.data)
            if args.action == "list":
                output = {
                    "active": store.active(args.ruleset),
                    "versions": versions(store.artifacts, args.ruleset),
                }
            elif args.action == "regress":
                output = store.regression(
                    args.ruleset, args.version, read_json(args.suite), args.threshold, args.baseline_version
                )
                code = 0 if output["passed"] else 1
            elif args.action == "activate":
                output = store.activate(args.ruleset, args.version)
            else:
                output = store.rollback(args.ruleset)
        elif args.command == "evaluate":
            from verisight.evaluation import run_plugin

            result = read_json(args.result)
            output = {
                "quality": run_plugin(
                    "quality", {"results": [result], "truth": read_json(args.truth) if args.truth else None}
                ),
                "evidence": run_plugin("evidence", {"result": result}),
            }
            write_json(args.out, output)
            code = 3 if any(x["status"] == "error" for x in output.values()) else 0
        else:
            import uvicorn
            from verisight.api import create_app

            uvicorn.run(create_app(args.data), host="127.0.0.1", port=args.port, access_log=False)
            return 0
        print(json.dumps(output, ensure_ascii=False, allow_nan=False))
        return code
    except Exception as exc:
        from verisight.util import ReviewError

        print(
            json.dumps(
                {
                    "execution_status": "error",
                    "error_code": str(exc) if isinstance(exc, ReviewError) else "command_failed",
                    "error_type": type(exc).__name__,
                }
            )
        )
        return 3
