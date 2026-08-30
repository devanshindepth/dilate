"""Dilate Console — production-hardening tests.

Covers the v0.2 hardening contract: health probe, security headers +
per-request nonce CSP, method guards (405 + Allow), malformed bodies, the
findings limit parameter, loopback-only binding policy, and friendly
port-in-use errors.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

import pytest

CONSOLE_SRC = Path(__file__).resolve().parents[1]
REPO_ROOT = CONSOLE_SRC.parents[1]
sys.path.insert(0, str(CONSOLE_SRC / "src"))
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_console.server import (  # noqa: E402
    ApiError,
    ConsoleHTTPServer,
    ConsoleServerError,
    _parse_limit,
    _check_host,
    make_handler,
    serve,
)

from test_data import FINDING, _write_evidence  # shape helpers
from test_server import get, post  # request helpers


@pytest.fixture()
def ctx(tmp_path: Path):
    from dilate_console.server import Ctx
    from dilate_pipe import ledger

    db = tmp_path / "ledger.sqlite3"
    ledger.record_run_started(db, repo_url="demo-repo")
    ledger.record_finding(db, FINDING)
    findings_dir = tmp_path / "findings"
    _write_evidence(findings_dir)
    return Ctx(repo_root=tmp_path, db_path=db,
               findings_dir=findings_dir, artifacts_dir=tmp_path / "artifacts")


@pytest.fixture()
def base(ctx):
    """Serve on an ephemeral localhost port; yield the base URL + server."""
    from http.server import ThreadingHTTPServer
    from threading import Thread

    index = "<html><body>console</body></html>"
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ctx, index))
    t = Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def raw_response(url: str):
    """Return the HTTPResponse without parsing (for header assertions)."""
    return urllib.request.urlopen(url, timeout=5)


# -- health ------------------------------------------------------------------

def test_health_probe(base: str) -> None:
    status, body = get(base + "/api/health")
    assert status == 200
    assert body["ok"] is True and body["service"] == "dilate-console"
    assert isinstance(body["version"], str) and body["version"]


def test_unknown_path_is_404_json(base: str) -> None:
    status, body = get(base + "/api/definitely-not-a-route")
    assert status == 404 and "error" in body


# -- method guards -----------------------------------------------------------

def test_wrong_method_get_on_post_route_405_with_allow(base: str) -> None:
    status, body = get(base + "/api/gate/request")
    assert status == 405 and "error" in body
    req = urllib.request.Request(base + "/api/gate/request", method="GET")
    try:
        urllib.request.urlopen(req, timeout=5)
        raise AssertionError("expected HTTPError")
    except urllib.error.HTTPError as e:
        assert e.code == 405
        assert e.headers.get("Allow") == "POST"


def test_post_to_read_route_405_with_allow_get(ctx) -> None:
    from http.server import ThreadingHTTPServer
    from threading import Thread

    httpd = ThreadingHTTPServer(("127.0.0.1", 0),
                                make_handler(ctx, "<html></html>"))
    from threading import Thread as _T
    t = _T(target=httpd.serve_forever, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        status, err = post(url + "/api/overview", {})
        assert status == 405 and "error" in err
        req = urllib.request.Request(url + "/api/overview", data=b"{}",
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        try:
            urllib.request.urlopen(req, timeout=5)
            raise AssertionError("expected HTTPError")
        except urllib.error.HTTPError as e:
            assert e.code == 405
            assert e.headers.get("Allow") == "GET"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_put_delete_patch_hit_405_not_crash(base: str) -> None:
    for method in ("PUT", "DELETE", "PATCH"):
        req = urllib.request.Request(base + "/api/overview", data=b"{}",
                                     method=method)
        try:
            urllib.request.urlopen(req, timeout=5)
            raise AssertionError(f"expected 405 for {method}")
        except urllib.error.HTTPError as e:
            assert e.code == 405
            assert e.headers.get("Allow") == "GET"


# -- security headers / CSP --------------------------------------------------

def test_security_headers_on_index(ctx) -> None:
    from http.server import ThreadingHTTPServer
    from threading import Thread

    index = ('<html><head><script nonce="{{NONCE}}">var x=1;</script></head>'
             '<body>hi</body></html>')
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ctx, index))
    t = Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            csp = r.headers.get("Content-Security-Policy", "")
            assert r.headers.get("X-Content-Type-Options") == "nosniff"
            assert r.headers.get("X-Frame-Options") == "DENY"
            assert r.headers.get("Referrer-Policy") == "no-referrer"
            assert "default-src 'none'" in csp
            # every placeholder replaced with a real nonce
            import re as _re
            nonces = _re.findall(r"nonce-([A-Za-z0-9_-]+)", csp)
            assert len(nonces) == 1
            assert "{{NONCE}}" not in r.read().decode()
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_nonce_differs_per_request(ctx) -> None:
    from http.server import ThreadingHTTPServer
    from threading import Thread

    index = "<html><body>hi</body></html>"
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ctx, index))
    t = Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        nonces = []
        for _ in range(2):
            with urllib.request.urlopen(url, timeout=5) as r:
                nonces.append(r.headers.get("Content-Security-Policy"))
        assert nonces[0] != nonces[1]  # fresh nonce per response
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_real_spa_carries_nonce_script(ctx) -> None:
    """The shipped index.html must use the {{NONCE}} token on its script tag."""
    src = (CONSOLE_SRC / "src" / "dilate_console" / "static"
           / "index.html").read_text(encoding="utf-8")
    assert '<script nonce="{{NONCE}}">' in src
    assert " onclick=" not in src  # inline handlers would die under CSP


# -- body handling -----------------------------------------------------------

def test_bad_content_length_rejected(base: str) -> None:
    req = urllib.request.Request(
        base + "/api/gate/request", data=b"{}",
        headers={"Content-Type": "application/json",
                 "Content-Length": "notanumber"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
        raise AssertionError("expected 400")
    except urllib.error.HTTPError as e:
        assert e.code == 400


def test_non_object_json_body_rejected(base: str) -> None:
    req = urllib.request.Request(
        base + "/api/gate/request", data=b"[1,2]",
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
        raise AssertionError("expected 400")
    except urllib.error.HTTPError as e:
        assert e.code == 400


# -- findings limit ------------------------------------------------------------

def test_parse_limit_bounds() -> None:
    assert _parse_limit({}) == 2000
    assert _parse_limit({"limit": "50"}) == 50
    for bad in ("0", "-1", "99999", "abc"):
        with pytest.raises(ApiError):
            _parse_limit({"limit": bad})


def test_findings_limit_endpoint(base: str) -> None:
    _, full = get(base + "/api/findings")
    assert full["total"] == 1
    _, limited = get(base + "/api/findings?limit=50")
    assert limited["returned"] == 1 and limited["total"] == 1
    status, err = get(base + "/api/findings?limit=zebra")
    assert status == 400


# -- binding policy ------------------------------------------------------------

def test_loopback_hosts_always_allowed() -> None:
    for host in ("127.0.0.1", "::1", "localhost"):
        _check_host(host, allow_remote=False)  # must not raise


def test_nonloopback_requires_opt_in() -> None:
    with pytest.raises(ConsoleServerError, match="allow-remote"):
        _check_host("0.0.0.0", allow_remote=False)
    with pytest.raises(ConsoleServerError, match="allow-remote"):
        _check_host("192.168.1.10", allow_remote=False)
    _check_host("0.0.0.0", allow_remote=True)  # explicit opt-in passes


def test_serve_port_in_use_is_friendly(tmp_path) -> None:
    blocker = ConsoleHTTPServer(("127.0.0.1", 0), make_handler(None, "<i/>"))
    port = blocker.server_address[1]
    try:
        with pytest.raises(ConsoleServerError, match="already in use"):
            serve(ctx=None, host="127.0.0.1", port=port, open_browser=False)
    finally:
        blocker.server_close()


def test_head_requests_answered(base: str) -> None:
    req = urllib.request.Request(base + "/", method="HEAD")
    with urllib.request.urlopen(req, timeout=5) as r:
        assert r.status == 200
