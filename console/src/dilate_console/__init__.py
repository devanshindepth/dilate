"""Dilate Console — the local web GUI over the temporal ledger.

Read-only surfaces (overview, findings + executed-evidence diffs, seam map,
cost dashboard) plus the two governed mutations the approval gate allows:
recording gated-action requests and recording the named human's decision.
Every mutation goes through `dilate_pipe.gate` / `dilate_pipe.ledger`, so the
GUI cannot bypass Rule 3 even by accident.
"""

__version__ = "0.2.0"
