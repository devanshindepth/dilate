# dilate-console

The Dilate control room — a zero-dependency local web GUI over the temporal
ledger, executed findings, seam map, cost dashboard, and the human approval
gate.

```sh
# from the repo root, in the project venv
./.venv/Scripts/python.exe -m dilate_console            # → http://127.0.0.1:8618
# or, after `uv pip install -e console`, the installed script:
dilate-console
```

Flags: `--repo ROOT` · `--host H` · `--port P` · `--no-browser` ·
`--allow-remote` · `--access-log` · `--version`

Surfaces:

| Tab | What it shows |
|---|---|
| Overview | latest run, finding counts by severity, eval numbers (recall / false headlines), pending approvals |
| Findings | every executed finding; click one for the baseline-vs-warped evidence diff table, Rule-2 clock-proof table, and repro command (`#/finding/F-0003` deep links) |
| Seam map | Scout's `artifacts/seams.json` — seams by kind/language, hottest files, searchable table |
| Cost dashboard | tokens + USD per pipeline stage from ledger counts |
| Approvals | pending gate requests with **Approve**/**Reject** (records *who* decided), plus the permanent audit trail |

The GUI is a view — it owns no state of its own. All reads come from
`ledger/dilate.sqlite3`, `findings/*.json`, and `artifacts/seams.json`; both
mutations (`gate/request`, `gate/decide`) call straight into
`dilate_pipe.gate`, so the approval-gate policy cannot be bypassed from the
browser.

## Production posture

- **Loopback-only by default.** The UI records real gate decisions, so a
  non-loopback bind requires the explicit `--allow-remote` opt-in; otherwise
  startup refuses with an explanation.
- **Security headers on every response** (`X-Content-Type-Options`,
  `X-Frame-Options: DENY`, `Referrer-Policy`) and a **per-request nonce CSP**
  (`default-src 'none'; script-src 'nonce-…'`) on the SPA — injected markup
  cannot execute, no external origins are contacted.
- **No inline JS handlers**: all events are delegated; the shipped HTML is
  asserted CSP-clean by test (`test_real_spa_carries_nonce_script`).
- **JSON everywhere**: unknown paths → `404`, wrong method → `405` + `Allow`,
  malformed bodies → `400`; handlers never leak exceptions to the socket thread.
- **Health probe**: `GET /api/health` → `{ok, service, version}` for monitors.
- **Bounded payloads**: request bodies capped at 64 KiB; `/api/findings`
  accepts `?limit=N` (default 2000) instead of unbounded dumps.
- **Resilient client**: fetches time out after 8 s, failures surface in a
  dismissible error banner with retry; overview/approvals auto-refresh every
  15 s while visible and never mid-edit.
- **Friendly startup errors**: port already in use / unreadable assets produce
  one-line messages and exit code 2, not tracebacks.

Tests: `.venv/Scripts/python.exe -m pytest console/tests -q` from repo root.
