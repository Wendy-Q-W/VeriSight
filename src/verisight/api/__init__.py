"""Loopback workstation API. No service credentials or cloud inference."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import difflib
import json
from pathlib import Path
import re

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import ValidationError
import yaml
from starlette.middleware.trustedhost import TrustedHostMiddleware

from verisight.audit import AuditService
from verisight.audit.report import html_report
from verisight.compiler import build, load, versions
from verisight.evidence import native_extract, render_page, validate_file
from verisight.models import AuditTask, MaterialInput
from verisight.util import ReviewError, atomic_write, file_hash, safe_path
from verisight.versioning import Store


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        total = 0

        async def limited():
            nonlocal total
            message = await receive()
            total += len(message.get("body", b""))
            if total > 26_000_000:
                raise ReviewError("request_size_limit")
            return message

        await self.app(scope, limited, send)


def create_app(data_dir: Path) -> FastAPI:
    store = Store(data_dir)
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="verisight")

    @asynccontextmanager
    async def lifespan(app):
        yield
        pool.shutdown(wait=True, cancel_futures=True)

    app = FastAPI(title="VeriSight", version="0.1.0", lifespan=lifespan)
    app.state.store = store
    app.add_middleware(BodyLimit)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])

    @app.middleware("http")
    async def security(request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-verisight") != "local":
            return JSONResponse({"error_code": "local_mutation_header_required"}, status_code=403)
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > 26_000_000:
            return JSONResponse({"error_code": "request_size_limit"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; frame-ancestors 'none'; object-src 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ReviewError)
    async def review_error(request, exc):
        code = str(exc)
        status = 404 if code.endswith("not_found") else 413 if "size_limit" in code else 409
        return JSONResponse({"error_code": code}, status_code=status)

    @app.exception_handler(ValidationError)
    async def validation_error(request, exc):
        return JSONResponse({"error_code": "contract_validation_error"}, status_code=422)

    @app.exception_handler(FileNotFoundError)
    async def missing(request, exc):
        return JSONResponse({"error_code": "file_not_found"}, status_code=404)

    def perform(tid, generation):
        if not store.transition(tid, "running", expected=["queued"], generation=generation):
            return
        result = AuditService(store.artifacts, store.root).run(store.request(tid))
        store.transition(
            tid,
            "error" if result["execution_status"] == "error" else "completed",
            result,
            expected=["running"],
            generation=generation,
        )

    @app.get("/health")
    def health():
        return {"status": "ok", "engine_version": "0.1.0", "storage_schema": 1}

    @app.get("/rulesets")
    def rulesets():
        return [
            {
                "rule_set_id": p.name,
                "active_version": store.active(p.name),
                "versions": [a["version"] for a in versions(store.artifacts, p.name)],
            }
            for p in sorted(store.artifacts.iterdir())
            if p.is_dir()
        ]

    @app.post("/rulesets")
    async def import_rules(request: Request):
        raw = await request.body()
        try:
            with store.lock:
                return build(raw, store.artifacts)
        except (ValueError, TypeError, yaml.YAMLError) as exc:
            if isinstance(exc, ReviewError):
                raise
            raise HTTPException(422, "invalid_policy") from None

    @app.get("/rulesets/{rid}/versions")
    def list_versions(rid: str):
        return versions(store.artifacts, rid)

    @app.get("/rulesets/{rid}/diff")
    def diff(rid: str, old: str, new: str):
        a, b = load(store.artifacts, rid, old), load(store.artifacts, rid, new)
        return {
            "diff": "\n".join(
                difflib.unified_diff(
                    json.dumps(a["ir"], indent=2).splitlines(),
                    json.dumps(b["ir"], indent=2).splitlines(),
                    fromfile=old,
                    tofile=new,
                )
            )
        }

    @app.post("/rulesets/{rid}/versions/{version}/regress")
    def regress(rid: str, version: str, payload: dict):
        return store.regression(
            rid,
            version,
            payload.get("cases", []),
            payload.get("threshold", 1.0),
            payload.get("baseline_version"),
        )

    @app.post("/rulesets/{rid}/versions/{version}/activate")
    def activate(rid: str, version: str):
        return store.activate(rid, version)

    @app.post("/rulesets/{rid}/rollback")
    def rollback(rid: str):
        return store.rollback(rid)

    @app.post("/materials")
    async def upload(request: Request, name: str):
        if not re.fullmatch(r"[a-zA-Z0-9_. -]{1,100}", name) or name.startswith(".") or ".." in name:
            raise ReviewError("unsafe_upload_name")
        chunks = bytearray()
        async for chunk in request.stream():
            chunks.extend(chunk)
            if len(chunks) > 10_000_000:
                raise ReviewError("upload_size_limit")
        data = bytes(chunks)
        sha = file_hash(data)
        path = safe_path(store.root, f"inputs/{sha}/{name}")
        atomic_write(path, data)
        try:
            media, actual = validate_file(path)
            native_extract(
                AuditTask(
                    task_id="validate-material",
                    rule_set_id="material-validation",
                    version="1.0.0",
                    product={},
                    review_date="2026-01-01",
                    materials=[
                        MaterialInput(material_id="incoming", role="document", path=f"inputs/{sha}/{name}")
                    ],
                ),
                store.root,
                False,
            )
        except ReviewError:
            path.unlink(missing_ok=True)
            raise
        store.put_file(data)
        return {"path": f"inputs/{sha}/{name}", "sha256": actual, "media_type": media, "original_name": name}

    @app.post("/audits")
    def submit(payload: dict):
        task = AuditTask.model_validate(payload).model_dump(mode="json")
        for material in task["materials"]:
            if not re.fullmatch(r"inputs/[a-f0-9]{64}/[a-zA-Z0-9_. -]{1,100}", material["path"]):
                raise ReviewError("unregistered_material_path")
            path = safe_path(store.root, material["path"])
            if not path.is_file() or file_hash(path.read_bytes()) != material["path"].split("/")[1]:
                raise ReviewError("material_hash_mismatch")
        if store.reserve(task):
            pool.submit(perform, task["task_id"], store.generation(task["task_id"]))
        return store.task(task["task_id"])

    @app.get("/audits")
    def tasks():
        return store.list_tasks()

    @app.get("/audits/{tid}")
    def task(tid: str):
        return store.task(tid)

    @app.get("/audits/{tid}/events")
    def events(tid: str):
        store.task(tid)
        return store.events(tid)

    @app.post("/audits/{tid}/cancel")
    def cancel(tid: str):
        store.task(tid)
        store.transition(tid, "cancelled", expected=["queued", "running"])
        return store.task(tid)

    @app.post("/audits/{tid}/retry")
    def retry(tid: str):
        store.task(tid)
        if not store.transition(tid, "queued", expected=["error", "interrupted", "cancelled"]):
            raise ReviewError("retry_not_allowed")
        pool.submit(perform, tid, store.generation(tid))
        return store.task(tid)

    @app.delete("/audits/{tid}")
    def delete(tid: str):
        store.delete(tid)
        return {"deleted": tid}

    @app.post("/retention")
    def retention(payload: dict):
        days = payload.get("days", 30)
        if type(days) is not int:
            raise ReviewError("invalid_retention_days")
        return {"deleted_tasks": store.prune(days)}

    @app.get("/audits/{tid}/report")
    def report(tid: str, format: str = "html"):
        record = store.task(tid)
        if record["result"] is None:
            raise ReviewError("task_result_not_found")
        if format == "json":
            return JSONResponse(
                record["result"], headers={"Content-Disposition": f'attachment; filename="{tid}.json"'}
            )
        if format != "html":
            raise ReviewError("unsupported_export_format")
        return HTMLResponse(html_report(record["result"]))

    @app.get("/evidence/{eid}")
    def evidence(eid: str, task_id: str):
        result = store.task(task_id)["result"]
        if not result:
            raise ReviewError("task_result_not_found")
        item = next((e for e in result["evidence"] if e["evidence_id"] == eid), None)
        if not item:
            raise ReviewError("evidence_not_found")
        return {
            **item,
            "source_url": f"/audits/{task_id}/materials/{item['material_id']}",
            "page_url": f"/audits/{task_id}/materials/{item['material_id']}/pages/{item['page_index']}",
        }

    def source(tid, mid):
        record = store.task(tid)
        if not record["result"]:
            raise ReviewError("task_result_not_found")
        material = next((m for m in record["result"]["materials"] if m["material_id"] == mid), None)
        original = next((m for m in store.request(tid)["materials"] if m["material_id"] == mid), None)
        if not material or not original:
            raise ReviewError("material_not_found")
        path = safe_path(store.root, original["path"])
        if file_hash(path.read_bytes()) != material["sha256"]:
            raise ReviewError("material_hash_mismatch")
        return material, path

    @app.get("/audits/{tid}/materials/{mid}")
    def material(tid: str, mid: str):
        info, path = source(tid, mid)
        return FileResponse(path, media_type=info["media_type"])

    @app.get("/audits/{tid}/materials/{mid}/pages/{index}")
    def page(tid: str, mid: str, index: int):
        info, path = source(tid, mid)
        if not 0 <= index < info["page_count"]:
            raise ReviewError("page_not_found")
        if info["media_type"] != "application/pdf":
            return FileResponse(path, media_type=info["media_type"])
        from fastapi.responses import Response

        return Response(render_page(path, index), media_type="image/png")

    @app.post("/audits/{tid}/feedback")
    def add_feedback(tid: str, payload: dict):
        return store.add_feedback(tid, payload.get("classification"), payload.get("note", ""))

    @app.get("/audits/{tid}/feedback")
    def feedback(tid: str):
        return store.feedback(tid)

    @app.post("/audits/{tid}/evaluate")
    def evaluate(tid: str, payload: dict):
        from verisight.evaluation import run_plugin

        result = store.task(tid)["result"]
        if not result:
            raise ReviewError("task_result_not_found")
        truth = {tid: payload["expected"]} if payload.get("expected") else None
        return {
            "quality": run_plugin("quality", {"results": [result], "truth": truth}),
            "evidence": run_plugin("evidence", {"result": result}),
        }

    static = Path(__file__).parents[1] / "web"

    @app.get("/", response_class=HTMLResponse)
    def index():
        return (static / "index.html").read_text(encoding="utf-8")

    @app.get("/favicon.ico")
    def favicon():
        from fastapi.responses import Response

        return Response(status_code=204)

    @app.get("/app.js")
    def script():
        return FileResponse(static / "app.js", media_type="text/javascript")

    @app.get("/style.css")
    def style():
        return FileResponse(static / "style.css", media_type="text/css")

    return app
