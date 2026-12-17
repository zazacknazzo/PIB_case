import asyncio
import json
import time

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.external import External
from app.main import create
from app.sales import Sales
from tests.test_opria import ASK, URL


def test_waha_noweb(tmp_path):
    replies = []
    me = {"id": "5511000000000@c.us"}

    def mock(r):
        if r.url.path.endswith("sessions/default"):
            return httpx.Response(200, json={"status": "WORKING", "me": me})
        if "/lids/" in r.url.path:
            return httpx.Response(
                200, json={"lid": "123456@lid", "pn": "5511000000001@c.us"}
            )
        if "check-exists" in r.url.path:
            return httpx.Response(
                200,
                json={"numberExists": True, "chatId": r.url.params["phone"] + "@c.us"},
            )
        assert r.url.path.endswith("sendText")
        replies.append(json.loads(r.content)["text"])
        return httpx.Response(
            201, json={"id": "true_123456@lid_X", "fromMe": True, "to": None}
        )

    env = {
        "PIB_ACCOUNT": "5511000000000",
        "PIB_ALLOWED": "5511000000001",
        "PIB_WAHA_KEY": "a" * 64,
        "PIB_HOOK_SECRET": "h" * 64,
    }
    with TestClient(
        create(tmp_path / "wa.db", env, httpx.MockTransport(mock)), base_url=URL
    ) as c:

        def hook(i, body, frm="123456@lid", stamp=None):
            return c.post(
                "/api/waha",
                headers={"X-Pib-Secret": "h" * 64},
                json={
                    "event": "message",
                    "session": "default",
                    "me": me,
                    "payload": {
                        "from": frm,
                        "fromMe": False,
                        "timestamp": stamp or time.time(),
                        "body": body,
                        "id": f"false_{frm}_{i}",
                    },
                },
            ).json()

        assert c.post("/api/waha", json={}).status_code == 403
        assert hook(0, "oi", stamp=1)["ignored"]
        assert hook(0, "oi", "5511000000002@c.us")["ignored"]
        assert hook(1, "oi")["accepted"]
        assert hook(2, ASK)["accepted"]
        p = c.get("/api/state").json()["services"][0]
        del p["sku"], p["floor"]
        assert c.put("/api/services/PELE", json=dict(p, cost=9000)).is_success
        hook(3, "confirmo")
        assert "180,00" in replies[-1]
        hook(4, "por 180?")
        hook(5, "confirmo")
        assert hook(5, "confirmo", "5511000000001@c.us")["duplicate"]
        state = c.get("/api/state").json()
        assert len(replies) == 5 and len(state["bookings"]) == 1
        assert state["money"]["due"] == 18000 and state["money"]["result"] == 0


@pytest.mark.parametrize(
    "failure",
    [
        "timeout",
        "value",
        "customer",
        "externalReference",
        "id",
        "type",
        "deleted",
        None,
    ],
)
def test_pix(tmp_path, failure):
    record = {}
    posts = []

    def transport(r):
        assert r.url.host == "api-sandbox.asaas.com"
        if r.method == "POST":
            posts.append(1)
            if failure == "timeout":
                raise httpx.ReadTimeout("unknown")
            record.update(json.loads(r.content), id="pay_demo", status="PENDING")
            return httpx.Response(200, json=record)
        if r.url.path.endswith("pixQrCode"):
            return httpx.Response(200, json={"payload": "sandbox"})
        record.update(status="RECEIVED")
        if failure:
            record["billingType" if failure == "type" else failure] = "invalid"
        return httpx.Response(200, json=record)

    env = {"PIB_ASAAS_KEY": "test", "PIB_ASAAS_CUSTOMER": "cus_test"}
    with TestClient(
        create(tmp_path / "a.db", env, httpx.MockTransport(transport)), base_url=URL
    ) as c:
        for i, text in enumerate([ASK, "confirmo"]):
            c.post("/api/chat", json={"text": text, "key": str(i)})

        def pay():
            return c.post("/api/bookings/1/pix", json={})

        def state():
            return c.get("/api/state").json()

        pay()
        if failure != "timeout":
            assert state()["bookings"][0]["checkout"] == "sandbox"
        assert state()["money"]["net"] == 0
        for _ in range(2):
            assert pay().is_error == bool(failure)
        assert len(posts) == 1 and state()["money"]["net"] == (0 if failure else 15000)
        assert c.post("/api/bookings/1/simulate", json={}).is_error
        assert c.post("/api/bookings/1/cancel", json={}).is_error


def test_adapters(tmp_path):
    sales = Sales(tmp_path / "e.db", False)
    sales.turn("a", "1", ASK)
    sales.turn("a", "2", "confirmo")
    cal = "test@group.calendar.google.com"
    env = {
        "PIB_OMIE_TEST": "true",
        "PIB_OMIE_KEY": "test",
        "PIB_OMIE_SECRET": "test",
        "PIB_GOOGLE_TEST": "true",
        "PIB_GOOGLE_CALENDAR": cal,
        "PIB_GOOGLE_TOKEN": "test",
    }
    busy = [{"start": "busy"}]
    events = []

    def mock(r):
        data = json.loads(r.content) if r.content else {}
        if r.url.host == "app.omie.com.br":
            assert data["call"] == "ConsultarCadastroServico" and data["param"] == [
                {"nCodServ": 7}
            ]
            return httpx.Response(
                200,
                json={
                    "intListar": {"nCodServ": 7},
                    "cabecalho": {"cDescricao": "Limpeza", "nPrecoUnit": 180},
                },
            )
        assert r.url.host == "www.googleapis.com"
        if r.url.path.endswith("freeBusy"):
            return httpx.Response(200, json={"calendars": {cal: {"busy": busy}}})
        if r.method == "POST":
            if events:
                return httpx.Response(409)
            events.append(data)
        return httpx.Response(200, json=dict(events[0], status="confirmed"))

    ext = External(sales, env, httpx.MockTransport(mock))
    assert asyncio.run(ext.service(7))["price"] == 18000
    with pytest.raises(HTTPException):
        asyncio.run(ext.project(1))
    assert not events
    busy.clear()
    for _ in range(2):
        assert asyncio.run(ext.project(1))["snapshot"]
    assert len(events) == 1
    assert "attendees" not in events[0] and events[0]["transparency"] == "transparent"


def test_openai_structured_and_fallback(tmp_path):
    def transport(r):
        assert r.url.host == "api.openai.com"
        body = json.loads(r.content)
        assert body["store"] is False
        if "falha" in body["input"]:
            raise httpx.ReadTimeout("timeout")
        result = json.dumps({"sku": "PELE", "intent": "schedule", "tone": "friendly"})
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": result}],
                    }
                ],
            },
        )

    with TestClient(
        create(
            tmp_path / "a.db",
            {"PIB_OPENAI_KEY": "mock"},
            httpx.MockTransport(transport),
        ),
        base_url=URL,
    ) as c:
        assert (
            c.post(
                "/api/chat",
                json={"key": "1", "text": "Quero cuidar do rosto amanhã às 14h"},
            ).json()["engine"]
            == "OpenAI"
        )
        assert (
            c.post("/api/chat", json={"key": "2", "text": ASK + " falha"}).json()[
                "engine"
            ]
            == "Regras"
        )


def test_ambiguous_receipt(tmp_path):
    import hashlib

    from app.receipts import reconcile
    from app.waha import Waha

    env = {
        "PIB_ACCOUNT": "5511000000000",
        "PIB_ALLOWED": "5511000000001",
        "PIB_WAHA_KEY": "a" * 64,
        "PIB_HOOK_SECRET": "h" * 64,
    }
    sales = Sales(tmp_path / "r.db", False)
    peer = (
        "wa-"
        + hashlib.sha256(("h" * 64 + env["PIB_ALLOWED"]).encode()).hexdigest()[:10]
    )
    t = sales.turn(peer, "1", "oi")
    with sales.db(True) as c:
        c.execute("UPDATE turns SET delivery='Aceito pelo WAHA'")
    msgs = [
        {
            "body": t["reply"],
            "timestamp": time.time(),
            "fromMe": True,
            "ackName": "READ",
        }
    ] * 2

    def mock(r):
        if "check-exists" in r.url.path:
            return httpx.Response(
                200, json={"numberExists": True, "chatId": "5511000000001@c.us"}
            )
        return httpx.Response(200, json=msgs)

    wa = Waha(env, httpx.MockTransport(mock))
    assert not asyncio.run(reconcile(wa, sales))
    msgs.pop()
    assert asyncio.run(reconcile(wa, sales)) == [(1, "Lida")]
    assert not asyncio.run(reconcile(wa, sales))
