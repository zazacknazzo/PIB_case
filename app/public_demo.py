"""Isolated demo. Only the demo port may be forwarded."""

import asyncio
import re
import secrets
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.staticfiles import StaticFiles

from .main import create

ROUTES = {
    "GET": r"/api/state",
    "POST": r"/api/(chat|expenses|credit|reset|bookings/[0-9]+/cancel)",
    "PUT": r"/api/services/(PELE|SOBR|MASS)",
}


@dataclass
class Session:
    app: object
    folder: TemporaryDirectory
    last: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    hits: deque = field(default_factory=deque)


def allow(queue, now, limit):
    while queue and queue[0] <= now - 60:
        queue.popleft()
    if len(queue) >= limit:
        return False
    queue.append(now)
    return True


class Demo:
    def __init__(self, host):
        self.host = host
        self.offline = host.startswith("localhost:")
        self.origin = ("http://" if self.offline else "https://") + host
        self.sessions = {}
        self.starts = deque()
        self.static = StaticFiles(
            directory="web/public-dist", html=True, check_dir=False
        )

    def new(self):
        folder = TemporaryDirectory()
        app = create(folder.name + "/demo.db", {"demo": True}, public_host=self.host)
        return Session(app, folder, time.monotonic())

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        conn = HTTPConnection(scope)
        path, method = scope["path"], scope["method"]
        origin = conn.headers.get("origin")
        entry = method == "GET" and path == "/"
        asset = method == "GET" and re.fullmatch(r"/assets/[\w.-]+", path)

        async def error(status, detail="Indisponível"):
            await JSONResponse({"detail": detail}, status)(scope, receive, send)

        if (
            conn.headers.get("host") != self.host
            or not (origin == self.origin or (origin is None and method == "GET"))
            or not (entry or asset or re.fullmatch(ROUTES.get(method, "(?!)"), path))
        ):
            return await error(403)
        if method != "GET":
            size = conn.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 5 or int(size) > 8192:
                return await error(413)

        now = time.monotonic()
        for key, old in list(self.sessions.items()):
            if not old.lock.locked() and now - old.last > 1800:
                del self.sessions[key]
                old.folder.cleanup()
        name = "opria-local" if self.offline else "__Host-opria"
        token = conn.cookies.get(name)
        fresh = token not in self.sessions

        async def respond(message):
            if message["type"] == "http.response.start":
                headers = message["headers"]
                headers.extend(
                    [
                        (b"cache-control", b"no-store"),
                        (b"x-frame-options", b"DENY"),
                        (
                            b"content-security-policy",
                            b"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
                        ),
                    ]
                )
                if entry and fresh:
                    cookie = f"{name}={token}; Path=/; HttpOnly; SameSite=Lax"
                    if not self.offline:
                        cookie += "; Secure"
                    headers.append((b"set-cookie", cookie.encode()))
            await send(message)

        if not asset and fresh:
            if not entry:
                return await error(401, "Sessão expirada. Recarregue a página.")
            if len(self.sessions) >= 180 or not allow(self.starts, now, 150):
                return await error(503, "Sala cheia. Tente novamente em instantes.")
            token = secrets.token_urlsafe(32)
            self.sessions[token] = self.new()
        if entry or asset:
            # Keep isolation tests runnable before the optional frontend build.
            if entry and not Path("web/public-dist/index.html").is_file():
                return await JSONResponse({"detail": "Build pendente"}, 503)(
                    scope, receive, respond
                )
            return await self.static(scope, receive, respond)

        session = self.sessions[token]
        if not allow(session.hits, now, 120):
            return await error(429, "Muitas ações. Aguarde um minuto.")
        async with session.lock:
            if self.sessions.get(token) is not session:
                return await error(409, "Sessão reiniciada. Recarregue a página.")
            session.last = now
            if path == "/api/reset":
                replacement = self.new()
                replacement.hits = session.hits
                self.sessions[token] = replacement
                session.folder.cleanup()
                return await JSONResponse({"ok": True})(scope, receive, respond)
            await session.app(scope, receive, respond)


if __name__ == "__main__":
    uvicorn.run(
        Demo(sys.argv[1]),
        host="127.0.0.1",
        port=int(sys.argv[2]) if len(sys.argv) > 2 else 8796,
        lifespan="off",
        access_log=False,
        proxy_headers=False,
        limit_concurrency=400,
    )
