#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if [ ! -e .venv/.deps ] || [ requirements.lock -nt .venv/.deps ]; then
  .venv/bin/python -m pip install -q -r requirements.lock
  touch .venv/.deps
fi
.venv/bin/python init.py
if [ "${1:-}" = "--web" ]; then export PIB_WEB_ONLY=1
else docker compose up -d || echo "WAHA indisponível. Use o chat web."; fi
exec .venv/bin/python -m uvicorn app.opria:create --factory --host 127.0.0.1 --port 8791 --no-access-log
