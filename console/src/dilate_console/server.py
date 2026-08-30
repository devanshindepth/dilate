"""Dilate Console HTTP API — read models + the two governed mutations.

Production posture:
* Read endpoints are pure views over ledger DB / findings/ / artifacts/.
* Mutations go through dilate_pipe.gate and dilate_pipe.ledger — the GUI has
  no SQL of its own, so it cannot weaken the approval gate (Rule 3).
* Loopback-only by default: binding a non-loopback host requires the explicit
  `--allow-remote` opt-in (the console can trigger real gate decisions, so it
  must not silently listen on a LAN).
* Every response carries security headers; the SPA ships under a per-request
  nonce CSP (`script-src 'nonce-…'`) so injected markup cannot execute.
* Unknown paths -> 404; known paths with the wrong method -> 405 + Allow.
"""

from __future__ import annotations

import errno
import json
import re
import secrets
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from . import data

__all__ = ["Ctx", "ApiError", "ConsoleServerError", "make_handler", "serve",
           "ConsoleHTTPServer"]

FINDING_ID_RE = re.compile(r"^F-\d{4}$")
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
MAX_BODY = 64 * 1024
DEFAULT_FINDINGS_LIMIT = 2000

BASE_SECURITY_HEADERS: tuple[tuple[str, str], ...] = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
)


@dataclass
class Ctx:
    repo_root: Path
    db_path: Path
    findings_dir: Path
    artifacts_dir: Path


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class ConsoleServerError(RuntimeError):
    """Startup failure with a user-facing explanation (port busy, unsafe host)."""


def _pipe_modules():
    """Import dilate_pipe lazily; console stays importable without it for reads."""
    from dilate_pipe import gate, ledger  # noqa: PLC0415

    return gate, ledger


def _require_pipe():
    try:
        return _pipe_modules()
    except ImportError as e:  # pragma: no cover - environment guard
        raise ApiError(500,
                       "dilate_pipe is required for this action "
                       f"(install the pipeline package): {e}") from e


def _parse_limit(body: dict, default: int = DEFAULT_FINDINGS_LIMIT) -> int:
    raw = body.get("limit")
    if raw is None:
        return default
    try:
        n = int(raw)
    except (TypeError, ValueError):
        raise ApiError(400, f"limit must be an integer, got {raw!r}") from None
    if n < 1 or n > DEFAULT_FINDINGS_LIMIT:
        raise ApiError(400,
                       f"limit out of range (1..{DEFAULT_FINDINGS_LIMIT}): {n}")
    return n


# ---------------------------------------------------------------------------
# Route handlers (pure functions: ctx + body -> payload)
# ---------------------------------------------------------------------------

def h_health(_ctx: Ctx, _body: dict) -> dict:
    """Liveness probe — no DB touched, safe for monitors."""
    from . import __version__

    return {"ok": True, "service": "dilate-console", "version": __version__}


def h_overview(ctx: Ctx, _body: dict) -> dict:
    return data.overview(ctx.db_path)


def h_findings(ctx: Ctx, body: dict) -> dict:
    items = data.list_findings(ctx.db_path, ctx.findings_dir)
    total_all = len(items)
    items = items[:_parse_limit(body)]
    by_sev: dict[str, int] = {}
    for f in items:
        by_sev[f.get("severity") or "unknown"] = \
            by_sev.get(f.get("severity") or "unknown", 0) + 1
    return {"total": total_all, "returned": len(items),
            "by_severity": by_sev, "findings": items}


def h_finding(ctx: Ctx, body: dict) -> dict:
    fid = body.get("id", "")
    if not FINDING_ID_RE.match(fid):
        raise ApiError(400, f"malformed finding id {fid!r}")
    f = data.get_finding(fid, ctx.findings_dir, db_path=ctx.db_path)
    if f is None:
        raise ApiError(404, f"no such finding: {fid}")
    return f


def h_seams(ctx: Ctx, _body: dict) -> dict:
    return data.seam_map(ctx.artifacts_dir / "seams.json")


def h_costs(ctx: Ctx, _body: dict) -> dict:
    return data.cost_dashboard(ctx.db_path)


def h_eval(ctx: Ctx, _body: dict) -> dict:
    return data.eval_status(ctx.artifacts_dir)


def h_approvals_list(ctx: Ctx, _body: dict) -> dict:
    import sqlite3

    con = sqlite3.connect(str(ctx.db_path))
    con.row_factory = sqlite3.Row
    try:
        pending = [dict(r) for r in con.execute(
            "SELECT id, finding_id, action, requested_at, status FROM"
            " pending_approvals ORDER BY requested_at DESC")]
        audit = [dict(r) for r in con.execute(
            "SELECT id, finding_id, action, decided_by, decided_at, decision"
            " FROM approvals ORDER BY decided_at DESC LIMIT 100")]
    finally:
        con.close()
    return {
        "pending": pending,
        "audit": audit,
        "policy": {
            "auto": sorted(AUTO_ACTIONS),
            "gated": ["open_pr", "comment", "notify"],
            "blocked": "everything outside the target repo (hard rule 3)",
        },
    }


AUTO_ACTIONS = ("write_report", "update_ledger", "run_in_sandbox")


def h_gate_request(ctx: Ctx, body: dict) -> dict:
    gate, _ledger = _require_pipe()
    action = body.get("action")
    finding_id = body.get("finding_id") or None
    if action not in gate.GATED_ACTIONS:
        raise ApiError(400,
                       f"action must be one of {sorted(gate.GATED_ACTIONS)}")
    if finding_id and not FINDING_ID_RE.match(finding_id):
        raise ApiError(400, f"malformed finding id {finding_id!r}")
    req = gate.request(ctx.db_path, action=action, finding_id=finding_id)
    return {"ok": True, **req}


def h_gate_decide(ctx: Ctx, body: dict) -> dict:
    gate, _ledger = _require_pipe()
    approval_id = body.get("approval_id")
    decision = body.get("decision")
    decided_by = (body.get("decided_by") or "").strip()
    if not approval_id or decision not in ("approved", "rejected"):
        raise ApiError(
            400, "approval_id and decision ('approved'|'rejected') are required")
    if not decided_by:
        raise ApiError(400,
                       "decided_by is required — the gate records WHO decided")
    try:
        gate.decide(ctx.db_path, approval_id, decision, decided_by)
    except gate.GateError as e:
        raise ApiError(409, str(e)) from e
    return {"ok": True, "approval_id": approval_id,
            "decision": decision, "decided_by": decided_by}


ROUTES: dict[str, tuple[str, Callable[[Ctx, dict], dict]]] = {
    "/api/health":            ("GET", h_health),
    "/api/overview":          ("GET", h_overview),
    "/api/findings":          ("GET", h_findings),
    "/api/finding":           ("GET", h_finding),
    "/api/seams":             ("GET", h_seams),
    "/api/costs":             ("GET", h_costs),
    "/api/eval":              ("GET", h_eval),
    "/api/approvals":         ("GET", h_approvals_list),
    "/api/gate/request":      ("POST", h_gate_request),
    "/api/gate/decide":       ("POST", h_gate_decide),
}


# ---------------------------------------------------------------------------
# HTTP plumbing
# ---------------------------------------------------------------------------

NONCE_TOKEN = "{{NONCE}}"


def _csp(nonce: str) -> str:
    # style attributes stay inline (dynamic bar widths); scripts require the
    # per-request nonce, so anything injected into the DOM cannot execute.
    return ("default-src 'none'; "
            f"script-src 'nonce-{nonce}'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


def make_handler(ctx: Ctx, index_html: str, *, access_log: bool = False):
    index_holder: dict[str, Any] = {
        "html": index_html,
        "src": Path(__file__).with_name("static").joinpath("index.html"),
    }

    def current_index() -> str:
        """Re-read index.html if it changed on disk (dev-friendly hot reload)."""
        try:
            src = index_holder["src"]
            mtime = src.stat().st_mtime
            if mtime != index_holder.get("mtime"):
                index_holder["html"] = src.read_text(encoding="utf-8")
                index_holder["mtime"] = mtime
        except OSError:
            pass
        return index_holder["html"]

    class Handler(BaseHTTPRequestHandler):
        server_version = "dilate-console/0.2"

        def log_message(self, fmt: str, *args) -> None:  # noqa: N802
            if access_log:
                super().log_message(fmt, *args)

        def _headers(self, status: int, ctype: str, length: int,
                     extra: list[tuple[str, str]] | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            for k, v in BASE_SECURITY_HEADERS:
                self.send_header(k, v)
            for k, v in (extra or []):
                self.send_header(k, v)
            self.end_headers()

        def _send_json(self, payload: Any, status: int = 200,
                       extra: list[tuple[str, str]] | None = None) -> None:
            raw = json.dumps(payload).encode("utf-8")
            try:
                self._headers(status, "application/json; charset=utf-8",
                              len(raw), extra)
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError):
                pass  # client hung up; nothing to send to

        def _qs_body(self) -> dict[str, Any]:
            query = urlparse(self.path).query
            if not query:
                return {}
            return {k: vals[0] for k, vals in parse_qs(query).items()}

        def _dispatch(self, method: str) -> None:
            path = urlparse(self.path).path
            if method == "GET" and path in ("/", "/index.html"):
                nonce = secrets.token_urlsafe(16)
                raw = current_index().replace(NONCE_TOKEN, nonce)\
                                      .encode("utf-8")
                try:
                    self._headers(200, "text/html; charset=utf-8", len(raw),
                                  [("Content-Security-Policy", _csp(nonce))])
                    self.wfile.write(raw)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
            route = ROUTES.get(path)
            if route is None:
                self._send_json({"error": "not found"}, 404)
                return
            if route[0] != method:
                self._send_json(
                    {"error": f"method {method} not allowed — "
                              f"use {route[0]}"},
                    405, extra=[("Allow", route[0])])
                return
            body: dict[str, Any] = {}
            if method == "POST":
                length_hdr = self.headers.get("Content-Length")
                try:
                    length = int(length_hdr or 0)
                    if length < 0:
                        raise ValueError
                except ValueError:
                    self._send_json(
                        {"error": "invalid Content-Length"}, 400)
                    return
                if length > MAX_BODY:
                    self._send_json({"error": "body too large"}, 413)
                    return
                try:
                    body = json.loads(self.rfile.read(length) or b"{}")
                    if not isinstance(body, dict):
                        raise ValueError("JSON object expected")
                except (json.JSONDecodeError, ValueError,
                        UnicodeDecodeError) as e:
                    self._send_json({"error": f"bad JSON body: {e}"}, 400)
                    return
            else:
                body = self._qs_body()
            try:
                self._send_json(route[1](ctx, body))
            except ApiError as e:
                self._send_json({"error": e.message}, e.status)
            except Exception as e:  # surface as 500 JSON, never crash thread
                if access_log:
                    super(Handler, self).log_message("500 on %s: %r",
                                                     path, e)
                self._send_json({"error": f"internal error: {e}"}, 500)

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

        def do_PUT(self) -> None:  # noqa: N802
            self._dispatch("PUT")

        def do_DELETE(self) -> None:  # noqa: N802
            self._dispatch("DELETE")

        def do_PATCH(self) -> None:  # noqa: N802
            self._dispatch("PATCH")

        def do_HEAD(self) -> None:  # noqa: N802
            # like GET but without a body — headers mirror GET, CSP included
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                nonce = secrets.token_urlsafe(16)
                self._headers(200, "text/html; charset=utf-8", 0,
                              [("Content-Security-Policy", _csp(nonce))])
            elif path in ROUTES:
                method = ROUTES[path][0]
                self._headers(200, "application/json; charset=utf-8", 0,
                              [("Allow", method)])
            else:
                self._send_json({"error": "not found"}, 404)

    return Handler


class ConsoleHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # deterministic EADDRINUSE across platforms


def _check_host(host: str, allow_remote: bool) -> None:
    if allow_remote or host in LOOPBACK_HOSTS:
        return
    raise ConsoleServerError(
        f"refusing to bind {host!r}: the console exposes approval-gate "
        "decisions and is loopback-only by default. Re-run with "
        "--allow-remote if you really mean it.")


def serve(ctx: Ctx, host: str = "127.0.0.1", port: int = 8618,
          open_browser: bool = False, *,
          allow_remote: bool = False, access_log: bool = False
          ) -> ConsoleHTTPServer:
    """Start (blocking) serving the console. Raises ConsoleServerError with a
    user-facing message instead of a raw traceback on startup failures."""
    _check_host(host, allow_remote)
    try:
        index = (Path(__file__).with_name("static").joinpath("index.html")
                 .read_text(encoding="utf-8"))
    except OSError as e:
        raise ConsoleServerError(
            f"console static assets missing/unreadable: {e}") from e
    handler = make_handler(ctx, index, access_log=access_log)
    try:
        httpd = ConsoleHTTPServer((host, port), handler)
    except OSError as e:
        if e.errno in (errno.EADDRINUSE, errno.EACCES) or getattr(
                e, "winerror", None) == 10048:
            raise ConsoleServerError(
                f"port {port} on {host} is already in use — "
                f"try --port with another value") from e
        raise ConsoleServerError(f"cannot bind {host}:{port}: {e}") from e
    scheme = "http"
    display = f"[{host}]" if ":" in host else host
    print(f"Dilate Console → {scheme}://{display}:{port}/  (Ctrl-C to stop)"
          + ("  [remote bindings ALLOWED]" if allow_remote else ""))
    if open_browser:
        import webbrowser

        webbrowser.open(f"{scheme}://{display}:{port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nconsole stopped")
    finally:
        httpd.server_close()
    return httpd
