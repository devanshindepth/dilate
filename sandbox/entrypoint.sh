#!/bin/sh
# Dilate mission entrypoint guard.
#
# Hard rule 2 (CONTEXT.md): a warped run must never masquerade as a real-time
# run. Refuse to start anything that isn't explicitly tagged as a mission so
# stray containers can't pollute evidence.
set -eu

if [ -z "${DILATE_MISSION_ID:-}" ]; then
    echo "[dilate] REFUSING to start: DILATE_MISSION_ID is not set." >&2
    echo "[dilate] Every container must belong to a tracked mission." >&2
    exit 87
fi

if [ -n "${DILATE_EPOCH:-}" ]; then
    echo "[dilate] mission=${DILATE_MISSION_ID} virtual-epoch=${DILATE_EPOCH} mode=${DILATE_MODE:-fixed}" >&2
else
    echo "[dilate] mission=${DILATE_MISSION_ID} clock=REAL_TIME (unwarped baseline)" >&2
fi

exec "$@"
