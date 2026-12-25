#!/usr/bin/env bash
set -euo pipefail

: "${MCP_BEARER_TOKEN:?Set MCP_BEARER_TOKEN}"
: "${VNC_PASSWORD:?Set a strong VNC_PASSWORD (at least 8 characters)}"
if [ "${#VNC_PASSWORD}" -lt 8 ]; then
  echo "VNC_PASSWORD must be at least 8 characters" >&2
  exit 1
fi
mkdir -p /data/chromium-profile
Xvfb :99 -screen 0 1440x900x24 -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
sleep 2
x11vnc -display :99 -rfbport 5900 -localhost -passwd "$VNC_PASSWORD" -forever -shared >/tmp/x11vnc.log 2>&1 &
websockify --web=/usr/share/novnc 6080 localhost:5900 >/tmp/websockify.log 2>&1 &
chromium --no-sandbox --disable-dev-shm-usage --no-first-run \
  --user-data-dir=/data/chromium-profile \
  --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 \
  --no-default-browser-check --disable-background-networking about:blank \
  >/tmp/chromium.log 2>&1 &
exec python -m fb_publisher
