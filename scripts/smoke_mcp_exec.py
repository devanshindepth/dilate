"""Day-3 exit check: Harness Builder missions driven through the dilate-clock MCP server.

Calls the real FastMCP tool handlers in-process (same pattern as day-1's
smoke_mcp.py): create a sandboxed mission over fixtures/py-expiry, warp it,
and exec the driver twice — proving the whole warp->exec->snapshot surface
works through the server API the TrueForge subagents will use.

Run:  ./.venv/Scripts/python.exe scripts/smoke_mcp_exec.py
Expected output ends with 'MCP-EXEC-SMOKE-OK'.
"""

import asyncio
import json
import sys

FIXTURE = "D:/coding/dilate/fixtures/py-expiry"


def _payload(result):
    """FastMCP returns content blocks; pull the JSON/text out of the first."""
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, list):
        block = result[0]
        text = getattr(block, "text", None) or str(block)
    else:
        text = getattr(result, "text", None) or str(result)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return {"raw": text}


async def main() -> int:
    from dilate_clock.server import mcp

    tools = {t.name for t in await mcp.list_tools()}
    need = {"sandbox_create", "clock_warp", "clock_step", "exec_cmd"}
    missing = need - tools
    if missing:
        print(f"FAIL — server missing tools: {sorted(missing)}")
        return 1

    created = _payload(await mcp.call_tool("sandbox_create", {"repo_path": FIXTURE}))
    mission = created["mission_id"]
    print("mission:", mission)

    warp = _payload(await mcp.call_tool(
        "clock_warp",
        {"mission_id": mission, "instant": "2026-08-15T12:00:00Z", "mode": "freeze"},
    ))
    print("warped to:", warp["effective_instant"])

    run1 = _payload(await mcp.call_tool(
        "exec_cmd", {"mission_id": mission, "cmd": ["python", "driver.py"]},
    ))
    if run1["exit"] != 0:
        print("FAIL — exec failed:", run1["stderr"][:400])
        return 1
    snap1 = json.loads(run1["stdout"][run1["stdout"].index("{"):])
    print("run@warp clock:", snap1["clock_now"])

    # Step from inside cust-002's renewal window (charged) to past its expiry
    # (inactive) — crossing the seeded time-bomb's behavioral boundary.
    step = _payload(await mcp.call_tool(
        "clock_step", {"mission_id": mission, "delta": "P45D"},
    ))
    run2 = _payload(await mcp.call_tool(
        "exec_cmd", {"mission_id": mission, "cmd": ["python", "driver.py"]},
    ))
    snap2 = json.loads(run2["stdout"][run2["stdout"].index("{"):])
    print("after step:", step["effective_instant"], "| run clock:", snap2["clock_now"])

    checks = {
        "warp reported frozen instant": warp["effective_instant"].startswith("2026-08-15T12:00:00"),
        "driver saw warped clock": snap1["clock_now"].startswith("2026-08-15"),
        "step moved the mission clock": snap2["clock_now"].startswith("2026-09-29"),
        "behavior differs across the step":
            snap1["total_charged_cents"] != snap2["total_charged_cents"],
    }
    ok = True
    for name, passed in checks.items():
        print(("PASS " if passed else "FAIL ") + name)
        ok = ok and passed

    destroyed = _payload(await mcp.call_tool("sandbox_destroy", {"mission_id": mission}))
    print("destroyed:", destroyed.get("status"))
    print("MCP-EXEC-SMOKE-" + ("OK" if ok else "BROKEN"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
