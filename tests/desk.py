"""Isolated receptionist fixture for pytest and web/desk.mjs."""

import json
from tempfile import TemporaryDirectory

import httpx
import uvicorn

from app.main import create

ENV = {
    "PIB_HOOK_SECRET": "q" * 64,
    "PIB_WAHA_KEY": "t" * 64,
    "PIB_ACCOUNT": "5511000000000",
    "PIB_ALLOWED": "5511000000001,5511000000002",
}


class Gateway:
    def __init__(self):
        self.sent = []
        self.account = ENV["PIB_ACCOUNT"]
        self.exists = True
        self.timeout = False

    def __call__(self, req):
        assert req.url.host == "127.0.0.1"
        if req.url.path.endswith("/sessions/default"):
            return httpx.Response(
                200, json={"status": "WORKING", "me": {"id": self.account + "@c.us"}}
            )
        if req.url.path.endswith("contacts/check-exists"):
            return httpx.Response(
                200,
                json={
                    "numberExists": self.exists,
                    "chatId": req.url.params["phone"] + "@c.us",
                },
            )
        assert req.url.path == "/api/sendText"
        data = json.loads(req.content)
        self.sent.append(data)
        if self.timeout:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(
            201, json={"id": str(len(self.sent)), "fromMe": True, "to": data["chatId"]}
        )


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        uvicorn.run(
            create(
                root + "/qa.db",
                dict(ENV, demo=True),
                httpx.MockTransport(Gateway()),
                port=8793,
            ),
            host="127.0.0.1",
            port=8793,
            access_log=False,
        )
