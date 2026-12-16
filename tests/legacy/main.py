import asyncio
import hashlib
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .brain import read
from .external import External
from .sales import Sales
from app.waha import Waha


class Chat(BaseModel):
    key: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=700)


def create(path=None, env=None, transport=None, port=8791):
    os.umask(0o077)
    if env is None:
        env = {
            **dotenv_values(".env", interpolate=False),
            "local": Path("runtime/local").is_file(),
        }
    wa = Waha(
        {} if os.getenv("PIB_WEB_ONLY") == "1" and path is None else env, transport
    )
    sales = Sales(path or "runtime/pib.sqlite3")
    ext = External(sales, env, transport)
    peers = set()
    locks = {}
    changed = asyncio.Lock()

    def state():
        return dict(
            **sales.state(),
            wa=wa.status,
            ai="OpenAI configurada"
            if env.get("PIB_OPENAI_KEY")
            else "Apple local"
            if env.get("local")
            else "Regras",
            erp="Omie · teste configurado" if ext.omie else "Local",
            pay="Asaas Sandbox" if ext.asaas else "Simulação",
        )

    async def notify():
        async with changed:
            data = state()

            async def emit(ws):
                try:
                    await asyncio.wait_for(ws.send_json(data), 2)
                except (OSError, RuntimeError, TimeoutError, WebSocketDisconnect):
                    peers.discard(ws)

            await asyncio.gather(*(emit(w) for w in list(peers)))

    async def monitor():
        while True:
            before = wa.status
            await wa.refresh()
            if wa.status != before:
                await notify()
            await asyncio.sleep(4)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(monitor())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def local(r):
        host = r.headers.get("host", "")
        return (
            host in (f"127.0.0.1:{port}", f"localhost:{port}")
            and r.headers.get("origin", "http://" + host) == "http://" + host
            and r.headers.get("sec-fetch-site", "none") in ("none", "same-origin")
        )

    @app.middleware("http")
    async def restrict(r: Request, call_next):
        if r.url.path != "/api/waha" and not local(r):
            return Response(status_code=403)
        if (
            r.method != "GET"
            and r.url.path != "/api/waha"
            and "application/json" not in r.headers.get("content-type", "")
        ):
            return Response(status_code=415)
        response = await call_next(r)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            }
        )
        return response

    @app.exception_handler(ValueError)
    async def invalid(_, e):
        return JSONResponse({"detail": str(e)}, status_code=400)

    @app.get("/api/state")
    async def snapshot():
        return state()

    @app.websocket("/ws")
    async def ws(w: WebSocket):
        if not local(w):
            return await w.close(4003)
        await w.accept()
        peers.add(w)
        try:
            await w.send_json(state())
            while True:
                await w.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            peers.discard(w)

    @app.patch("/api/products/{sku}")
    async def edit(sku: str, changes: dict):
        if set(changes) - {"cost", "stock", "minimum", "fee", "price"}:
            raise HTTPException(400)
        limit = sales.edit(sku, **changes)
        await notify()
        return {"floor": limit}

    async def handle(peer, key, text, n=None, chat=None):
        async with locks.setdefault(peer, asyncio.Lock()):
            with sales.db() as c:
                k = hashlib.sha256((peer + "|" + key).encode()).hexdigest()
                if c.execute("SELECT 1 FROM turns WHERE k=?", (k,)).fetchone():
                    return {"duplicate": True}
                paused = c.execute(
                    "SELECT paused FROM talks WHERE peer=?", (peer,)
                ).fetchone()
            ai = await read(text, env, transport) if not paused or not paused[0] else {}
            result = sales.turn(peer, key, text, ai)
            await notify()
            if n and result.get("reply"):
                status = await wa.send(n, chat, result["reply"])
                with sales.db(True) as c:
                    c.execute(
                        "UPDATE turns SET delivery=? WHERE id=?", (status, result["id"])
                    )
                    if status != "Aceito pelo WAHA":
                        c.execute("UPDATE talks SET offer=NULL WHERE peer=?", (peer,))
                        sales.log(
                            c,
                            "no",
                            "Resposta sem confirmação",
                            status + " · sem reenvio automático",
                            peer=peer,
                        )
                await notify()
            if result.get("order"):
                uid = result["order"]
                await ext.export(uid)
                if ext.asaas:
                    with suppress(HTTPException):
                        await ext.pay(uid)
                await notify()
            if n and result.get("reply"):
                return {"accepted": True}
            return result

    @app.post("/api/chat")
    async def chat_api(d: Chat):
        if not d.text.strip():
            raise HTTPException(400)
        return await handle("web", d.key, d.text.strip())

    @app.post("/api/waha")
    async def hook(r: Request):
        if not wa.auth(r.headers.get("x-pib-secret", "")):
            raise HTTPException(403)
        if len(await r.body()) > 65536:
            raise HTTPException(413)
        event = await r.json()
        try:
            item = await wa.inbound(event) if isinstance(event, dict) else None
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            item = None
        if item is None:
            return {"ignored": True}
        n, raw, key, text = item
        return await handle(
            "wa-" + hashlib.sha256((wa.secret + n).encode()).hexdigest()[:10],
            key,
            text,
            n,
            raw,
        )

    @app.post("/api/omie")
    async def pull():
        try:
            return await ext.pull()
        finally:
            await notify()

    @app.post("/api/orders/{uid}/pay")
    async def payment(uid: int):
        try:
            await ext.pay(uid)
            return {"ok": True}
        finally:
            await notify()

    @app.post("/api/pair")
    async def pair():
        if not wa.ready:
            raise HTTPException(409, "Configure os números e as chaves do PIB")
        await wa.refresh(start=True)
        await notify()
        return {"status": wa.status}

    @app.get("/api/qr")
    async def qr():
        if wa.status != "Aguardando QR":
            raise HTTPException(409)
        try:
            img = (await wa.api("GET", "default/auth/qr")).content
            if img.startswith(b"\x89PNG"):
                return Response(img, media_type="image/png")
        except httpx.HTTPError:
            pass
        raise HTTPException(503)

    @app.get("/parear")
    async def private_pair():
        from fastapi.responses import FileResponse

        return FileResponse("pair.html")

    if Path("web/dist").exists():
        app.mount("/", StaticFiles(directory="web/dist", html=True))
    return app
