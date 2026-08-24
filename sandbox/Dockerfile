# syntax=docker/dockerfile:1
# Dilate mission sandbox base image.
#
# Ships everything every mission needs; per-mission language deps are installed
# by the Harness Builder inside the container, never baked here.
# The entrypoint guard refuses to start unless DILATE_MISSION_ID is set, so an
# untracked stray container can never be mistaken for a mission.

FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        libfaketime \
        faketime \
        tzdata \
        nodejs \
        npm \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY shims/sitecustomize.py       /opt/dilate/shims/sitecustomize.py
COPY shims/js_require.js          /opt/dilate/shims/dilate-shim.js

ENV PYTHONPATH=/opt/dilate/shims \
    NODE_PATH=/opt/dilate/shims \
    PYTHONSTARTUP=/dev/null

COPY entrypoint.sh /opt/dilate/entrypoint.sh
RUN chmod +x /opt/dilate/entrypoint.sh
ENTRYPOINT ["/opt/dilate/entrypoint.sh"]
CMD ["sleep", "infinity"]
