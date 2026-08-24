"""Day-1 exit check: does the Dilate Clock MCP server register all its tools?

Run:  ./.venv/Scripts/python.exe scripts/smoke_mcp.py
Expected output ends with 'SMOKE-OK' and exit code 0.
"""

import asyncio
import sys


def main() -> int:
    from dilate_clock.server import mcp

    tools = asyncio.run(mcp.list_tools())
    names = sorted(t.name for t in tools)
    print("registered tools:", names)

    expected = {
        "sandbox_create",
        "sandbox_destroy",
        "clock_warp",
        "clock_step",
        "clock_set_tz",
        "exec_cmd",
    }
    missing = expected - set(names)
    if missing:
        print(f"FAIL — missing tools: {sorted(missing)}")
        return 1

    # End-to-end logic check without docker: warp/step state machine.
    from dilate_clock import faketime

    plan = faketime.freeze("2027-02-28T23:59:00[America/New_York]")
    stepped = faketime.step(plan, "PT2H")
    assert stepped.env["TZ"] == "America/New_York"
    assert stepped.env["FAKETIME"].startswith("2027-03-01")  # crossed midnight
    print("warp/step state machine:", stepped.env["FAKETIME"], "tz=", stepped.env["TZ"])
    print("SMOKE-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
