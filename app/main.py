import asyncio
import hashlib
import os
from contextlib import asynccontextmanager, suppress
from datetime import date
from pathlib import Path

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import credit, finance
from .agenda import free, hm, now
from .brain import context, luna, read, speak
from .external import External
from .receipts import reconcile
from .sales import Sales, floor
from .waha import Waha


class Service(BaseModel):
    model_config = {"strict": True, "extra": "forbid"}
    name: str = Field(min_length=2, max_length=60)
    staff: str = Field(min_length=2, max_length=40)
    price: int = Field(gt=0, le=9999999)
    cost: int = Field(ge=0, le=9999999)
    duration: int = Field(ge=15, le=480)
    fee: int = Field(ge=0, lt=10000)
    minimum: int = Field(ge=0, lt=10000)


class Bill(BaseModel):
    key: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=2, max_length=80)
    amount: int = Field(gt=0, le=99999999, strict=True)


class Scenario(BaseModel):
    amount: int | None = Field(default=None, ge=0, le=99999999)
    model_config = {"strict": True, "extra": "forbid"}
    months: int = Field(ge=1, le=120)
    debt: int | None = Field(default=None, ge=0, le=99999999)
    coverage: int = Field(default=15000, ge=10000, le=50000)
    rate: int = Field(ge=0, le=10000)
    stress: int = Field(ge=0, le=10000)


class Handoff(BaseModel):
    model_config = {"strict": True, "extra": "forbid"}
    manual: bool


class Chat(BaseModel):
    model_config = {"strict": True, "extra": "forbid"}
    key: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=700)


def create(path=None, env=None, transport=None, port=8791, public_host=None):
    if public_host and (not path or env != {"demo": True}):
        raise ValueError("A demonstração pública exige uma base isolada.")
    os.umask(0o077)
    if env is None:
        env = {
            **dotenv_values(".env", interpolate=False),
            "local": Path("runtime/local").is_file(),
        }
    wa = Waha(
        {} if os.getenv("PIB_WEB_ONLY") == "1" and path is None else env, transport
    )
    sales = Sales(path or "runtime/opria.sqlite3", seed=path is None or env.get("demo"))
    if public_host:
        from datetime import timedelta

        with sales.db(True) as c:
            p = c.execute("SELECT * FROM services WHERE sku='MASS'").fetchone()
            sales.book(c, "demo", p, now().date() + timedelta(days=1), 600, p["price"])
    ext = External(sales, env, transport)
    peers = set()
    locks = {}
    changed = asyncio.Lock()

    def state():
        return dict(
            **sales.state(),
            wa=wa.status,
            canPair=not public_host and wa.ready,
            ai=("GPT-6 Luna" if luna(env) else "OpenAI configurada")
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
        minute = None
        while True:
            before = wa.status
            receipts = []
            if await wa.refresh() and transport is None:
                with suppress(
                    httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError
                ):
                    receipts = await reconcile(wa, sales, recent=True)
            if receipts or wa.status != before or minute != now().minute:
                minute = now().minute
                await notify()
            await asyncio.sleep(4)

    @asynccontextmanager
    async def lifespan(app):
        # A restart between sendText and its acknowledgement must not retry a send.
        with sales.db(True) as c:
            c.execute(
                "UPDATE turns SET delivery='Incerto' WHERE engine='Equipe' AND delivery='Pendente'"
            )
        task = asyncio.create_task(monitor())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def local(r):
        host = r.headers.get("host", "")
        if public_host:
            origin = (
                "http://" if public_host.startswith("localhost:") else "https://"
            ) + host
            return host == public_host and r.headers.get("origin", origin) == origin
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

    @app.put("/api/services/{sku}")
    async def edit(sku: str, d: Service):
        if public_host:
            original = next(s for s in sales.state()["services"] if s["sku"] == sku)
            if any(original[k] != v for k, v in d.model_dump().items() if k != "cost"):
                raise ValueError("Altere somente o custo.")
        result = sales.edit(None if sku == "new" else sku, d.model_dump())
        await notify()
        return result

    @app.get("/api/slots")
    async def slots(sku: str, day: date):
        with sales.db() as c:
            p = c.execute("SELECT * FROM services WHERE sku=?", (sku,)).fetchone()
            if not p:
                raise ValueError("Selecione um serviço.")
            return [hm(m) for m in free(c, p, day)] if floor(p) <= p["price"] else []

    @app.post("/api/expenses")
    async def expense(d: Bill):
        with sales.db(True) as c:
            finance.expense(c, "manual:" + d.key, d.title, d.amount)
        await notify()
        return {"ok": True}

    @app.post("/api/expenses/{uid}/settle")
    async def settle(uid: int):
        with sales.db(True) as c:
            finance.settle(c, uid)
        await notify()
        return {"ok": True}

    @app.post("/api/bookings/{uid}/{op}")
    async def operate(uid: int, op: str):
        try:
            if op == "pix":
                await ext.pay(uid)
            else:
                if op not in ("done", "cancel", "refund", "simulate") or (
                    op == "simulate" and ext.asaas
                ):
                    raise ValueError("Operação indisponível.")
                with sales.db(True) as c:
                    finance.action(c, uid, op)
            return {"ok": True}
        finally:
            await notify()

    @app.post("/api/credit")
    async def estimate(d: Scenario):
        with sales.db(True) as c:
            extra = 0
            if public_host:
                from .sales import CATALOG

                original = {row[0]: row[5] for row in CATALOG}
                # Hypothesis for future unscheduled work only, never reprice bookings.
                extra = 40 * sum(
                    cost - original[sku]
                    for sku, cost in c.execute("SELECT sku,cost FROM services")
                )
            return credit.estimate(c, d.model_dump(), monthly_delta=extra)

    def conversation(peer):
        if peer != "web" and not wa.contact(peer):
            raise HTTPException(403, "Contato indisponível.")
        return locks.setdefault(peer, asyncio.Lock())

    @app.put("/api/conversations/{peer}/handoff")
    async def handoff(peer: str, d: Handoff):
        async with conversation(peer):
            sales.handoff(peer, d.manual)
            await notify()
            return {"manual": d.manual}

    @app.post("/api/conversations/{peer}/reply")
    async def reply(peer: str, d: Chat):
        text = d.text.strip()
        if not text:
            raise HTTPException(400, "Escreva sua resposta.")
        async with conversation(peer):
            result = sales.operator_reply(peer, d.key, text)
            if result.get("duplicate"):
                return result
            if peer != "web":
                n = wa.contact(peer)
                chat = await wa.destination(n)
                status = await wa.send(n, chat, text) if chat else "Bloqueado"
                with sales.db(True) as c:
                    c.execute(
                        "UPDATE turns SET delivery=? WHERE id=?", (status, result["id"])
                    )
                result["delivery"] = status
            await notify()
            return result

    async def handle(peer, key, text, n=None, chat=None):
        async with locks.setdefault(peer, asyncio.Lock()):
            with sales.db() as c:
                k = hashlib.sha256((peer + "|" + key).encode()).hexdigest()
                if c.execute("SELECT 1 FROM turns WHERE k=?", (k,)).fetchone():
                    return {"duplicate": True}
                silent = c.execute(
                    """SELECT 1 FROM talks t LEFT JOIN handoffs h ON t.peer=h.peer
                    WHERE t.peer=? AND (t.paused OR h.peer IS NOT NULL)""",
                    (peer,),
                ).fetchone()
                history = context(c, peer)
                services = [
                    dict(p) for p in c.execute("SELECT sku,name,staff FROM services")
                ]
            ai = {}
            generated = None
            if not silent and (env.get("local") or env.get("PIB_OPENAI_KEY")):
                ai = await read(text, env, transport, history, services)
                brief = sales.preview(peer, text, ai)
                if brief:
                    writing = await speak(
                        text, brief, history, env, transport, services
                    )
                    if writing:
                        generated = (brief, *writing)
                if ai.get("engine"):
                    ai["label"] = (
                        "GPT-6 Luna"
                        if ai["engine"] == "OpenAI" and luna(env)
                        else ai["engine"]
                    ) + " · interpretação"
            result = sales.turn(peer, key, text, ai, generated)
            await notify()
            if n and result.get("reply"):
                status = await wa.send(n, chat, result["reply"])
                with sales.db(True) as c:
                    c.execute(
                        "UPDATE turns SET delivery=? WHERE id=?", (status, result["id"])
                    )
                    if status != "Aceito pelo WAHA":
                        c.execute("UPDATE talks SET offer=NULL WHERE peer=?", (peer,))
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
        try:
            event = await r.json()
        except ValueError:
            raise HTTPException(400)
        try:
            item = await wa.inbound(event) if isinstance(event, dict) else None
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            item = None
        if item is None:
            return {"ignored": True}
        n, raw, key, text = item
        return await handle(
            wa.peer(n),
            key,
            text,
            n,
            raw,
        )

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
