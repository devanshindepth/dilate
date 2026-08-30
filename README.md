# Dilate ⏳

> **The colleague who tests your code in the future.**

Dilate maps every place your code touches the clock, then *travels through time*
inside a sandboxed replica of your repository — warping the virtual clock across
DST transitions, leap days, month ends, and hardcoded expiry dates — to catch the
bugs that are green today and detonate later. Every finding ships with executed
proof, and a human approves anything that leaves the machine.

Built for the **TrueForge Agent Harness Hackathon** (Aug 24–30, 2026).
Full story and implementation plan: [`docs/PLAN.md`](docs/PLAN.md).
Working context for agents and humans: [`CONTEXT.md`](CONTEXT.md).

## Status

✅ Hackathon v0.1.0 Ready — see `CONTEXT.md` for the live checklist.

## Quickstart (dev)

```bash
uv venv && source .venv/Scripts/activate   # Windows git-bash: . .venv/Scripts/activate
uv pip install -e mcp/dilate-clock pytest
pytest mcp/dilate-clock/tests -v
```

<!-- Tag v0.1.0 -->

<!-- Tag v0.1.0 -->

<!-- Tag v0.1.0 -->
