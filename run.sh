#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if [ ! -e .venv/.deps ] || [ requirements.lock -nt .venv/.deps ]; then
    .venv/bin/python -m pip install -q -r requirements.lock
    touch .venv/.deps
fi
.venv/bin/python init.py
if [ "$(uname)" = Darwin ] && command -v xcrun >/dev/null && { [ ! -x runtime/local ] || [ local.swift -nt runtime/local ]; }; then
    xcrun swiftc -parse-as-library local.swift -o runtime/local || echo "Modelo Apple indisponível. Contingência por regras."
fi
if [ ! -d web/node_modules ]; then (cd web && npm ci --no-audit --no-fund); fi
if [ ! -e web/dist/index.html ] || [ -n "$(find web/src web/index.html web/package-lock.json -newer web/dist/index.html -print -quit)" ]; then
    (cd web && npm run build)
fi
if [ "${1:-}" != "--web" ]; then
    docker compose up -d --no-recreate || echo "WAHA indisponível. Use o chat web."
else
    export PIB_WEB_ONLY=1
fi
exec .venv/bin/python -m uvicorn app.main:create --factory --host 127.0.0.1 --port 8791 --no-access-log
