"""Standalone Ópria demo; preserves the original PIB app and WAHA transport."""
import asyncio
import hashlib
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from datetime import timedelta
import httpx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from .opria_domain import Opria, now, cents
from .opria_ai import classify
from .waha import Waha

ROOT=Path(__file__).resolve().parent.parent
class Chat(BaseModel):
    key: str=Field(min_length=1,max_length=128)
    text: str=Field(min_length=1,max_length=700)

def create(path=None,env=None,transport=None,port=8791,seed=True):
    if env is None: env=dotenv_values(ROOT/".env",interpolate=False)
    (ROOT/"runtime").mkdir(exist_ok=True)
    store=Opria(path or ROOT/"runtime/opria.sqlite3",seed=seed)
    wa=Waha({} if os.getenv("PIB_WEB_ONLY")=="1" and path is None else env,transport)
    asaas=bool(env.get("PIB_ASAAS_KEY") and env.get("PIB_ASAAS_CUSTOMER"))
    peers=set()
    locks={}
    broadcast=asyncio.Lock()
    def state(): return dict(store.snapshot(),wa=wa.status,asaas=asaas,ai=bool(env.get("PIB_OPENAI_KEY")))
    async def notify():
        async with broadcast:
            data=state()
            async def emit(w):
                try: await asyncio.wait_for(w.send_json(data),2)
                except (OSError,RuntimeError,TimeoutError,WebSocketDisconnect): peers.discard(w)
            await asyncio.gather(*(emit(w) for w in list(peers)))
    async def monitor():
        while True:
            before=wa.status
            await wa.refresh()
            if before!=wa.status: await notify()
            await asyncio.sleep(4)
    @asynccontextmanager
    async def lifespan(app):
        task=asyncio.create_task(monitor())
        try: yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError): await task
    app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    def local(r):
        host=r.headers.get("host","")
        return host in (f"127.0.0.1:{port}",f"localhost:{port}") and r.headers.get("origin","http://"+host)=="http://"+host and r.headers.get("sec-fetch-site","none") in ("none","same-origin")
    @app.middleware("http")
    async def restrict(r:Request,call_next):
        if r.url.path!="/api/waha" and not local(r): return Response(status_code=403)
        if r.method!="GET" and r.url.path!="/api/waha" and "application/json" not in r.headers.get("content-type",""): return Response(status_code=415)
        response=await call_next(r)
        response.headers.update({"Cache-Control":"no-store","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff"})
        return response
    @app.exception_handler(ValueError)
    async def invalid(_,e): return JSONResponse({"detail":str(e)},400)
    @app.get("/api/state")
    async def snapshot(): return state()
    @app.websocket("/ws")
    async def ws(w:WebSocket):
        if not local(w): return await w.close(4003)
        await w.accept(); peers.add(w)
        try:
            await w.send_json(state())
            while True: await w.receive_text()
        except WebSocketDisconnect: pass
        finally: peers.discard(w)
    async def handle(peer,key,body,n=None,chat=None):
        async with locks.setdefault(peer,asyncio.Lock()):
            with store.db() as c:
                k=hashlib.sha256((peer+"|"+key).encode()).hexdigest()
                if c.execute("SELECT 1 FROM messages WHERE key=?",(k,)).fetchone(): return {"duplicate":True}
                p=c.execute("SELECT paused FROM proposals WHERE peer=?",(peer,)).fetchone()
            hint=await classify(body,env,transport) if not (p and p["paused"]) else None
            result=store.say(peer,key,body,hint)
            await notify()
            if n and result.get("reply"):
                status=await wa.send(n,chat,result["reply"])
                store.delivered(result["id"],status,peer)
                await notify()
            return result
    @app.post("/api/chat")
    async def chat(d:Chat): return await handle("web",d.key,d.text.strip())
    @app.post("/api/waha")
    async def hook(r:Request):
        if not wa.auth(r.headers.get("x-pib-secret","")): raise HTTPException(403)
        if len(await r.body())>65536: raise HTTPException(413)
        try:
            event=await r.json()
            item=await wa.inbound(event) if isinstance(event,dict) else None
        except (httpx.HTTPError,ValueError,TypeError,AttributeError): item=None
        if not item: return {"ignored":True}
        n,raw,key,body=item
        await handle("wa-"+hashlib.sha256((wa.secret+n).encode()).hexdigest()[:10],key,body,n,raw)
        return {"accepted":True}
    @app.patch("/api/services/{sid}")
    async def edit(sid:str,changes:dict):
        value=store.edit(sid,changes); await notify(); return {"floor":value}
    @app.post("/api/bookings/{bid}/{action}")
    async def booking(bid:int,action:str):
        if action=="simular_pagamento" and asaas: raise HTTPException(409,"Use o sandbox configurado.")
        if action not in ("realizar","simular_pagamento","cancelar"): raise HTTPException(404)
        store.action(bid,action); await notify(); return {"ok":True}
    @app.post("/api/expenses")
    async def expense(d:dict):
        store.expense(d.get("description"),d.get("amount"),d.get("due") or ""); await notify(); return {"ok":True}
    @app.post("/api/expenses/{eid}/pay")
    async def expense_paid(eid:int):
        store.pay_expense(eid); await notify(); return {"ok":True}
    @app.post("/api/asaas/{bid}")
    async def payment(bid:int):
        if not asaas: raise HTTPException(409,"Asaas Sandbox não configurado.")
        with store.db(True) as c:
            b=c.execute("SELECT * FROM bookings WHERE id=?",(bid,)).fetchone()
            if not b or b["status"]=="Cancelado" or b["paid"]: raise HTTPException(409,"Agendamento indisponível.")
            if not b["charge"]:
                if b["payment"]!="Pendente": raise HTTPException(409,"Confira a cobrança pelo identificador no sandbox antes de tentar novamente.")
                c.execute("UPDATE bookings SET payment='Gerando' WHERE id=?",(bid,))
        try:
            async with httpx.AsyncClient(transport=transport,trust_env=False,timeout=10) as client:
                url="https://api-sandbox.asaas.com/v3/payments"
                headers={"access_token":env["PIB_ASAAS_KEY"],"User-Agent":"OpriaDemo/1.0"}
                if b["charge"]: response=await client.get(url+"/"+b["charge"],headers=headers)
                else: response=await client.post(url,headers=headers,json={"customer":env["PIB_ASAAS_CUSTOMER"],"billingType":"PIX","value":b["price"]/100,"externalReference":b["ref"],"dueDate":str(now().date()+timedelta(days=1))})
                row=response.raise_for_status().json()
                if row["customer"]!=env["PIB_ASAAS_CUSTOMER"] or row["externalReference"]!=b["ref"] or cents(row["value"])!=b["price"] or not isinstance(row["id"],str) or not row["id"].startswith("pay_") or (b["charge"] and row["id"]!=b["charge"]): raise ValueError()
                received=row["status"]=="RECEIVED"
                with store.db(True) as c:
                    c.execute("UPDATE bookings SET charge=?,payment=?,paid=?,paid_at=? WHERE id=? AND paid=0",(row["id"],"Sandbox recebido" if received else "Sandbox · "+str(row["status"]),int(received),now().date().isoformat() if received else None,bid))
        except (httpx.HTTPError,ValueError,KeyError,TypeError):
            with store.db(True) as c:
                if not b["charge"]: c.execute("UPDATE bookings SET payment='Verificar no Asaas' WHERE id=? AND paid=0",(bid,))
            await notify()
            raise HTTPException(502,"Confirme a cobrança no sandbox. Não haverá reenvio automático.")
        await notify(); return {"ok":True}
    @app.post("/api/pair")
    async def pair():
        if not wa.ready: raise HTTPException(409,"Configure o número e os participantes no .env.")
        await wa.refresh(start=True); await notify(); return {"status":wa.status}
    @app.get("/api/qr")
    async def qr():
        if wa.status!="Aguardando QR": raise HTTPException(409)
        try:
            img=(await wa.api("GET","default/auth/qr")).content
            if img.startswith(b"\x89PNG"): return Response(img,media_type="image/png")
        except httpx.HTTPError: pass
        raise HTTPException(503)
    @app.get("/parear")
    async def pair_page(): return FileResponse(ROOT/"pair.html")
    @app.get("/")
    async def index(): return FileResponse(ROOT/"opria/index.html")
    @app.get("/opria.js")
    async def js(): return FileResponse(ROOT/"opria/app.js",media_type="application/javascript")
    @app.get("/opria.css")
    async def css(): return FileResponse(ROOT/"opria/style.css",media_type="text/css")
    return app
