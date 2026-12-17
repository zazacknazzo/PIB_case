"""Temporary HTTPS demo, one isolated SQLite database per browser."""

import secrets
import sys
import time
from tempfile import TemporaryDirectory

import uvicorn
from starlette.requests import HTTPConnection
from starlette.responses import PlainTextResponse

from .main import create


class Demo:
    def __init__(self, host):
        self.host = host
        self.sessions = {}

    async def __call__(self, scope, receive, send):
        conn = HTTPConnection(scope)
        ws = scope["type"] == "websocket"
        path = scope["path"]
        origin = conn.headers.get("origin")
        allowed = (
            conn.headers.get("host") == self.host
            and (
                origin == "https://" + self.host
                or (not origin and not ws and scope["method"] == "GET")
            )
            and path.rstrip("/") not in ("/api/qr", "/api/pair", "/parear", "/api/waha")
        )
        if not allowed:
            if ws:
                return await send({"type": "websocket.close", "code": 1008})
            return await PlainTextResponse("Indisponível", 403)(scope, receive, send)

        now = time.monotonic()
        for key, (_, folder, last, active) in list(self.sessions.items()):
            if not active and now - last > 3600:
                del self.sessions[key]
                folder.cleanup()
        token = conn.cookies.get("__Host-opria")
        fresh = token not in self.sessions
        if fresh:
            if ws:
                return await send({"type": "websocket.close", "code": 1008})
            if path != "/" or len(self.sessions) >= 100:
                return await PlainTextResponse(
                    "Reabra a demonstração em instantes.", 503
                )(scope, receive, send)
            token = secrets.token_urlsafe(32)
            folder = TemporaryDirectory()
            app = create(
                folder.name + "/demo.db", {"demo": True}, public_host=self.host
            )
            self.sessions[token] = [app, folder, now, 0]

        async def respond(message):
            if fresh and message["type"] == "http.response.start":
                cookie = f"__Host-opria={token}; Path=/; Secure; HttpOnly; SameSite=Lax"
                message["headers"].append((b"set-cookie", cookie.encode()))
            await send(message)

        session = self.sessions[token]
        session[3] += 1
        try:
            await session[0](scope, receive, respond)
        finally:
            session[2] = time.monotonic()
            session[3] -= 1


if __name__ == "__main__":
    uvicorn.run(
        Demo(sys.argv[1]),
        host="127.0.0.1",
        port=8796,
        lifespan="off",
        access_log=False,
        proxy_headers=False,
    )
