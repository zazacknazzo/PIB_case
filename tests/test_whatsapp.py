import time

import httpx
from fastapi.testclient import TestClient

from tests.legacy.main import create


def test_private_wa(tmp_path):
    calls = []

    def mock(r):
        if r.url.path.endswith("/sessions/default"):
            return httpx.Response(
                200, json={"status": "WORKING", "me": {"id": "5511000000000@c.us"}}
            )
        assert r.url.path == "/api/sendText"
        calls.append(r.read())
        raise httpx.ReadTimeout("ambiguous")

    env = {
        "PIB_HOOK_SECRET": "h" * 64,
        "PIB_WAHA_KEY": "a" * 64,
        "PIB_ACCOUNT": "5511000000000",
        "PIB_ALLOWED": "5511000000001",
    }
    app = create(tmp_path / "a.db", env, httpx.MockTransport(mock))
    with TestClient(app, base_url="http://127.0.0.1:8791") as c:

        def hook(i, s, frm="5511000000001@c.us", key="h" * 64):
            return c.post(
                "/api/waha",
                headers={"X-Pib-Secret": key},
                json={
                    "event": "message",
                    "session": "default",
                    "me": {"id": "5511000000000@c.us"},
                    "payload": {
                        "id": i,
                        "fromMe": False,
                        "from": frm,
                        "body": s,
                        "timestamp": int(time.time()),
                    },
                },
            )

        assert hook("1", "oi", key="").status_code == 403
        for frm in ["123@g.us", "status@broadcast"]:
            assert hook("1", "oi", frm).json()["ignored"]
        assert not calls
        assert hook("2", "Fone por 450").json()["accepted"]
        assert hook("2", "Fone por 450").json()["duplicate"]
        assert len(calls) == 1
        assert c.get("/api/state").json()["turns"][0]["delivery"] == "Incerto"


def test_waha_full_flow_verified_lid(tmp_path):
    sent = []
    session = {"status": "WORKING", "me": {"id": "5511000000000@c.us"}}

    def mock(r):
        if r.url.path.endswith("sessions/default"):
            return httpx.Response(200, json=session)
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
        import json

        sent.append(json.loads(r.content)["text"])
        return httpx.Response(
            201, json={"key": {"remoteJid": "123456@lid", "fromMe": True, "id": "X"}}
        )

    env = {
        "PIB_HOOK_SECRET": "h" * 64,
        "PIB_WAHA_KEY": "a" * 64,
        "PIB_ACCOUNT": "5511000000000",
        "PIB_ALLOWED": "5511000000001",
    }
    with TestClient(
        create(tmp_path / "wa.db", env, httpx.MockTransport(mock)),
        base_url="http://127.0.0.1:8791",
    ) as c:

        def post(i, text, frm="123456@lid", stamp=None):
            return c.post(
                "/api/waha",
                headers={"X-Pib-Secret": "h" * 64},
                json={
                    "event": "message",
                    "session": "default",
                    "me": session["me"],
                    "payload": {
                        "from": frm,
                        "fromMe": False,
                        "id": f"false_{frm}_{i}",
                        "timestamp": int(time.time()) if stamp is None else stamp,
                        "body": text,
                    },
                },
            ).json()

        assert post(1, "oi", "5511000000002@c.us")["ignored"]
        assert post(1, "oi", stamp=1)["ignored"]
        session["me"]["id"] = "5511000000003@c.us"
        assert post(1, "oi")["ignored"]
        session["me"]["id"] = "5511000000000@c.us"
        assert post(1, "Fone por 450")["accepted"]
        c.patch("/api/products/AURA", json={"cost": 36000})
        assert post(2, "CONFIRMO")["accepted"]
        assert "480,00" in sent[-1]
        assert post(3, "Por 480?")["accepted"]
        assert post(4, "CONFIRMO")["accepted"]
        assert post(4, "CONFIRMO", "5511000000001@c.us")["duplicate"]
        state = c.get("/api/state").json()
        assert len(sent) == 4 and len(state["orders"]) == 1
        assert (
            state["orders"][0]["total"] == 48000 and state["products"][0]["stock"] == 23
        )
        assert state["orders"][0]["peer"] != "web"
        for _ in range(2):
            c.post("/api/orders/1/pay", json={})
        assert c.get("/api/state").json()["orders"][0]["payment"] == "Simulado"
        assert (
            c.get("/api/state", headers={"Origin": "http://other"}).status_code == 403
        )
