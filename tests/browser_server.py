"""Run from repository root with python -m tests.browser_server."""

from tempfile import TemporaryDirectory

import uvicorn

from app.main import create

with TemporaryDirectory() as root:
    uvicorn.run(
        create(root + "/qa.db", {"local": True}, port=8792),
        host="127.0.0.1",
        port=8792,
        access_log=False,
    )
