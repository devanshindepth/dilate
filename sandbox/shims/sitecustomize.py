# Dilate library-level clock shim (Python).

# Installed into sandboxes via PYTHONPATH as sitecustomize.py, this module
# re-points the datetime/time modules at the virtual clock described by
# DILATE_EPOCH / DILATE_MODE / DILATE_RATE.
#
# Contract (CONTEXT.md hard rule 2): if DILATE_EPOCH is set we MUST activate
# fully or TERMINATE THE PROCESS LOUDLY. CPython swallows sitecustomize import
# errors as warnings (exit code stays 0!), so activation failure calls
# os._exit(86) — a warped run that silently uses the wall clock is worse than
# a dead run. Without DILATE_EPOCH this file does nothing and stays harmless
# for unwarped runs.

import sys as _sys

_EPOCH = None

try:
    import os as _os
    import time as _time
    import datetime as _datetime_module
    from datetime import date as _date_class
    from datetime import datetime as _datetime_class
    from datetime import timedelta as _timedelta
    from datetime import timezone as _timezone

    _EPOCH = _os.environ.get("DILATE_EPOCH")
    if _EPOCH:
        _BASE = _datetime_class.fromisoformat(_EPOCH)
        if _BASE.tzinfo is None:
            raise RuntimeError(f"[dilate-shim] DILATE_EPOCH must be tz-aware, got {_EPOCH!r}")
        _MODE = _os.environ.get("DILATE_MODE", "fixed")
        _RATE = float(_os.environ.get("DILATE_RATE", "1"))
        _T0 = _time.monotonic()

        def _virtual_now():
            if _MODE == "flow":
                elapsed = (_time.monotonic() - _T0) * _RATE
                return _BASE + _timedelta(seconds=elapsed)
            return _BASE

        class _DilateDateTime(_datetime_class):
            """Drop-in replacement honoring the virtual clock."""

            @classmethod
            def now(cls, tz=None):
                current = _virtual_now()
                if tz is not None:
                    return current.astimezone(tz)
                # Naive callers get the base's own wall representation — the
                # same tradeoff freezegun makes; findings must not depend on it.
                return current.replace(tzinfo=None)

            @classmethod
            def utcnow(cls):
                return _virtual_now().astimezone(_timezone.utc).replace(tzinfo=None)

        class _DilateDate(_date_class):
            @classmethod
            def today(cls):
                return _virtual_now().date()

        def _fake_time():
            return _virtual_now().timestamp()

        # Patch the MODULES' attributes (allowed), never the classes themselves
        # (heap types are immutable and assignment raises TypeError).
        _datetime_module.datetime = _DilateDateTime
        _datetime_module.date = _DilateDate
        _time.time = _fake_time

        print(
            f"[dilate-shim] ACTIVE epoch={_EPOCH} mode={_MODE} rate={_RATE}",
            file=_sys.stderr,
        )
except Exception as _exc:  # noqa: BLE001 — fail LOUD, never silently
    print(f"[dilate-shim] FAILED to activate: {_exc!r}", file=_sys.stderr)
    if _EPOCH:
        # CPython ignores sitecustomize exceptions; force the failure to count.
        _sys.stderr.flush()
        _os._exit(86)
