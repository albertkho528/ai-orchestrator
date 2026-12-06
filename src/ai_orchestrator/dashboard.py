"""Localhost-only HTTP server for the ai-orchestrator web dashboard (stdlib ThreadingHTTPServer + SSE)."""

from __future__ import annotations

import json
import queue
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from ai_orchestrator.dashboard_ui import load_static_asset, render_dashboard_html
from ai_orchestrator.engine import (
    DuplicateArtifactError,
    OrchestratorEngine,
    OrchestratorError,
    StateTransitionError,
)
from ai_orchestrator.models import VALID_RUN_KINDS
from ai_orchestrator.security import generate_session_token, validate_localhost_request

STATIC_MIME_TYPES: dict[str, str] = {
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}

STRICT_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


class DashboardServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        engine: OrchestratorEngine,
        session_token: str,
    ) -> None:
        self.engine = engine
        self.session_token = session_token
        self.stop_event = threading.Event()
        super().__init__(server_address, DashboardRequestHandler)

    def shutdown(self) -> None:
        self.stop_event.set()
        super().shutdown()


class DashboardRequestHandler(BaseHTTPRequestHandler):
    server: DashboardServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_common_security_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")

    def _send_json(self, status: int, payload: Any) -> None:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self._send_common_security_headers()
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html: str) -> None:
        raw = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Content-Security-Policy", STRICT_CSP)
        self._send_common_security_headers()
        self.end_headers()
        self.wfile.write(raw)

    def _send_static(self, filename: str) -> None:
        if filename not in STATIC_MIME_TYPES:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown static asset: {filename}"})
            return
        raw = load_static_asset(filename)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", STATIC_MIME_TYPES[filename])
        self.send_header("Content-Length", str(len(raw)))
        self._send_common_security_headers()
        self.end_headers()
        self.wfile.write(raw)

    def _handle_sse(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        sub = self.server.engine.event_bus.subscribe()
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while not self.server.stop_event.is_set():
                try:
                    msg = sub.get(timeout=1.0)
                    event_name = msg.get("event", "message")
                    data = json.dumps(msg.get("payload", {}))
                    chunk = f"event: {event_name}\ndata: {data}\n\n".encode("utf-8")
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.engine.event_bus.unsubscribe(sub)

    def _check_security(self, require_token: bool) -> bool:
        ok, reason = validate_localhost_request(
            host_header=self.headers.get("Host"),
            origin_header=self.headers.get("Origin"),
            token_header=self.headers.get("X-Orchestrator-Token"),
            expected_token=self.server.session_token,
            require_token=require_token,
        )
        if not ok:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": reason})
            return False
        return True

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 5 * 1024 * 1024:
            raise OrchestratorError("Request body exceeds 5 MB limit.")
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        return json.loads(raw) if raw.strip() else {}

    def do_GET(self) -> None:
        if not self._check_security(require_token=False):
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        eng = self.server.engine

        try:
            if path == "/" or path == "/index.html":
                self._send_html(render_dashboard_html(self.server.session_token))
                return
            if path.startswith("/static/"):
                self._send_static(path.removeprefix("/static/"))
                return
            if path == "/api/events":
                self._handle_sse()
                return
            if path == "/api/overview":
                include_demo = qs.get("include_demo", ["0"])[0] in {"1", "true", "yes"}
                hourly_rate = float(qs.get("hourly_rate", ["25"])[0])
                kinds = tuple(VALID_RUN_KINDS) if include_demo else ("real", "benchmark")
                runs = eng.list_runs()
                report = eng.get_report(hourly_rate=hourly_rate, include_kinds=kinds)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "report": report,
                        "runs": runs,
                        "counts": {
                            "active": sum(
                                1
                                for r in runs
                                if r["status"]
                                in {"awaiting_response", "artifact_imported", "verification_failed", "escalated", "blocked"}
                            ),
                            "pending_human": sum(
                                1
                                for r in runs
                                if r["status"] in {"awaiting_response", "escalated", "verified", "blocked"}
                            ),
                            "approved": sum(1 for r in runs if r["status"] == "approved"),
                            "failed_or_blocked": sum(
                                1 for r in runs if r["status"] in {"verification_failed", "blocked"}
                            ),
                        },
                    },
                )
                return
            if path == "/api/tasks":
                self._send_json(HTTPStatus.OK, {"tasks": eng.list_tasks()})
                return
            if path == "/api/providers":
                self._send_json(HTTPStatus.OK, {"providers": eng.load_providers()})
                return
            if path == "/api/priors":
                self._send_json(HTTPStatus.OK, eng.load_priors())
                return
            if path == "/api/recommendations":
                domain = qs.get("domain", ["general"])[0]
                max_cost = float(qs.get("max_cost", ["0"])[0])
                hourly_rate = float(qs.get("hourly_rate", ["25"])[0])
                include_demo = qs.get("include_demo", ["0"])[0] in {"1", "true", "yes"}
                prefer_auto = qs.get("prefer_automated", ["0"])[0] in {"1", "true", "yes"}
                cost_tier = qs.get("cost_tier", ["all"])[0]
                goal = qs.get("goal", ["balanced"])[0]
                top_k = int(qs.get("top_k", ["16"])[0])
                kinds = tuple(VALID_RUN_KINDS) if include_demo else ("real", "benchmark")
                rec = eng.get_recommendations(
                    domain=domain,
                    max_cost_usd=max_cost,
                    hourly_rate=hourly_rate,
                    include_kinds=kinds,
                    prefer_automated=prefer_auto,
                    cost_tier_filter=cost_tier,
                    goal=goal,
                    top_k=top_k,
                )
                self._send_json(HTTPStatus.OK, rec)
                return
            if path == "/api/doctor":
                self._send_json(HTTPStatus.OK, eng.run_doctor())
                return
            if path == "/api/demo":
                self._send_json(HTTPStatus.CREATED, eng.start_interactive_demo())
                return
            if path == "/api/benchmark-suite":
                workers = body.get("workers") or []
                if not isinstance(workers, list) or not workers:
                    raise ValueError("Provide a non-empty `workers` list.")
                res = eng.run_benchmark_suite(
                    workers=[str(w) for w in workers],
                    sandbox_mode=str(body.get("sandbox_mode", "subprocess")),
                    approve_spend=bool(body.get("approve_spend", False)),
                )
                self._send_json(HTTPStatus.OK, res)
                return
            if path == "/api/runs":
                self._send_json(HTTPStatus.OK, {"runs": eng.list_runs()})
                return
            if path.startswith("/api/runs/"):
                parts = path.strip("/").split("/")
                if len(parts) == 3:
                    self._send_json(HTTPStatus.OK, eng.get_run_detail(parts[2]))
                    return
                if len(parts) == 4 and parts[3] == "diff":
                    a = int(qs.get("a", ["1"])[0])
                    b = int(qs.get("b", ["2"])[0])
                    self._send_json(HTTPStatus.OK, {"diff": eng.diff_attempts(parts[2], a, b)})
                    return
                if len(parts) == 4 and parts[3] == "download":
                    state = eng.load_state(parts[2])
                    if not state.approved_artifact:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "No approved artifact."})
                        return
                    art_path = Path(state.approved_artifact)
                    data = art_path.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Disposition", f'attachment; filename="{art_path.name}"')
                    self.send_header("Content-Length", str(len(data)))
                    self._send_common_security_headers()
                    self.end_headers()
                    self.wfile.write(data)
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
        except (OrchestratorError, ValueError, FileNotFoundError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def do_POST(self) -> None:
        if not self._check_security(require_token=True):
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        eng = self.server.engine

        try:
            body = self._read_json_body()
            if path == "/api/tasks":
                res = eng.create_task_file(body)
                self._send_json(HTTPStatus.CREATED, res)
                return
            if path == "/api/providers":
                providers = body.get("providers")
                if not isinstance(providers, list):
                    raise ValueError("Expected `providers` list.")
                self._send_json(HTTPStatus.OK, {"providers": eng.save_providers(providers)})
                return
            if path == "/api/priors":
                saved = eng.save_priors(body)
                self._send_json(HTTPStatus.OK, saved)
                return
            if path == "/api/runs":
                res = eng.prepare_run(
                    task_path=Path(body["task_path"]),
                    run_id=body.get("run_id") or None,
                    worker=body.get("worker") or None,
                    run_kind=str(body.get("run_kind", "real")),
                )
                self._send_json(HTTPStatus.CREATED, res)
                return
            if path.startswith("/api/runs/"):
                parts = path.strip("/").split("/")
                if len(parts) == 4:
                    run_id, action = parts[2], parts[3]
                    if action == "preview":
                        res = eng.preview_extraction(
                            run_id=run_id,
                            raw_text=str(body.get("raw_text", "")),
                            import_mode=str(body.get("import_mode", "auto")),
                            block_index=body.get("block_index"),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if action == "import":
                        res = eng.import_response(
                            run_id=run_id,
                            raw_text=str(body.get("raw_text", "")),
                            import_mode=str(body.get("import_mode", "auto")),
                            human_minutes=float(body.get("human_minutes", 1.5)),
                            api_cost_usd=float(body.get("api_cost_usd", 0.0)),
                            block_index=body.get("block_index"),
                            author_worker=body.get("author_worker") or None,
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if action == "verify":
                        res = eng.verify_run(
                            run_id=run_id,
                            sandbox_mode=str(body.get("sandbox_mode", "subprocess")),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if action == "repair":
                        res = eng.repair_run(
                            run_id=run_id,
                            worker=body.get("worker") or None,
                            transport_only=bool(body.get("transport_only", False)),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if action == "auto-run":
                        res = eng.auto_run(
                            run_id=run_id,
                            sandbox_mode=str(body.get("sandbox_mode", "subprocess")),
                            approve_spend=bool(body.get("approve_spend", False)),
                            auto_approve=bool(body.get("auto_approve", False)),
                            max_steps=int(body.get("max_steps", 6)),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if action == "approve":
                        res = eng.approve_run(run_id=run_id)
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if action == "cancel":
                        res = eng.cancel_run(
                            run_id=run_id, reason=str(body.get("reason", "Cancelled in dashboard"))
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
        except DuplicateArtifactError as exc:
            self._send_json(HTTPStatus.CONFLICT, {"error": str(exc), "code": "duplicate_artifact"})
        except StateTransitionError as exc:
            self._send_json(HTTPStatus.CONFLICT, {"error": str(exc), "code": "invalid_transition"})
        except (OrchestratorError, PermissionError, ValueError, KeyError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})


def create_server(
    runs_dir: Path,
    workspace_root: Path | None = None,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> DashboardServer:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError(
            f"Refusing to bind dashboard to non-localhost interface `{host}`. Use 127.0.0.1."
        )
    engine = OrchestratorEngine(runs_dir=runs_dir, workspace_root=workspace_root)
    token = generate_session_token()
    return DashboardServer((host, port), engine=engine, session_token=token)


def serve_dashboard(
    runs_dir: Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    server = create_server(runs_dir=runs_dir, host=host, port=port)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}/"
    print(f"ai-orchestrator v0.4.1 dashboard running at {url}")
    print("Bound strictly to localhost with per-session CSRF + strict CSP. Press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.shutdown()
        server.server_close()
