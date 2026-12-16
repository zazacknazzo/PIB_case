import time

import httpx
from fastapi.testclient import TestClient

from app.main import create
from app.waha import Waha
from tests.desk import ENV, Gateway

BASE = "http://127.0.0.1:8791"


def client(tmp_path, g, env=ENV):
    return TestClient(
        create(tmp_path / "desk.db", env, httpx.MockTransport(g)), base_url=BASE
    )


def inbound(c, uid, body, n=1):
    return c.post(
        "/api/waha",
        headers={"x-pib-secret": ENV["PIB_HOOK_SECRET"]},
        json={
            "session": "default",
            "event": "message",
            "me": {"id": ENV["PIB_ACCOUNT"] + "@c.us"},
            "payload": {
                "from": f"551100000000{n}@c.us",
                "fromMe": False,
                "timestamp": time.time(),
                "id": uid,
                "body": body,
            },
        },
    ).json()


def state(c):
    return c.get("/api/state").json()


def endpoint(c):
    return "/api/conversations/" + state(c)["turns"][0]["peer"]


def test_manual_persists_and_isolates(tmp_path):
    g = Gateway()
    with client(tmp_path, g) as c:
        assert inbound(c, "1", "Limpeza de pele amanhã às 14h")["accepted"]
        assert state(c)["offers"]
        path = endpoint(c)
        q = {"key": "1", "text": "Boa tarde!"}
        assert c.post(path + "/reply", json=q).status_code == 400
        assert c.put(path + "/handoff", json={"manual": True}).is_success
        assert not state(c)["offers"]
        assert inbound(c, "2", "CONFIRMO")["reply"] == ""
        assert inbound(c, "2", "CONFIRMO")["duplicate"]
        assert state(c)["threads"][0]["waiting"]
        assert len(g.sent) == 1
        assert inbound(c, "1", "oi", 2)["accepted"]
        assert len(g.sent) == 2
    with client(tmp_path, g) as c:
        assert state(c)["threads"][0]["manual"]
        assert c.post(path + "/reply", json=q).json()["delivery"] == "Aceito pelo WAHA"
        assert c.post(path + "/reply", json=q).json()["duplicate"]
        assert len(g.sent) == 3 and g.sent[-1]["chatId"] == "5511000000001@c.us"
        assert g.sent[-1]["text"] == q["text"]
        assert not state(c)["threads"][0]["waiting"]
        assert c.put(path + "/handoff", json={"manual": False}).is_success
        assert inbound(c, "3", "CONFIRMO")["accepted"]
        assert not state(c)["bookings"]
        assert not state(c)["ledger"]
        assert "551100000000" not in str(state(c))


def test_no_model_during_handoff_or_manual_opt_out(tmp_path):
    g = Gateway()
    with client(tmp_path, g) as c:
        inbound(c, "1", "Olá")
        path = endpoint(c)
        c.put(path + "/handoff", json={"manual": True})
    with client(tmp_path, g, dict(ENV, PIB_OPENAI_KEY="fake")) as c:
        assert inbound(c, "2", "Oi")["reply"] == ""
        assert inbound(c, "3", "SAIR")["reply"] == ""
        assert state(c)["threads"][0]["paused"]
        q = {"key": "y", "text": "ok"}
        assert c.post(path + "/reply", json=q).status_code == 400
        assert inbound(c, "4", "oi")["ignored"]
        assert inbound(c, "5", "VOLTAR")["reply"] == ""
        assert c.post(path + "/reply", json=q).is_success
        assert len(g.sent) == 2


def test_no_arbitrary_recipients_or_implicit_retry(tmp_path):
    g = Gateway()
    with client(tmp_path, g) as c:
        path = "/api/conversations/"
        for target, status in [
            ("5511000000008", 403),
            (Waha(ENV, None).peer("5511000000001"), 400),
        ]:
            assert (
                c.put(path + target + "/handoff", json={"manual": True}).status_code
                == status
            )
        inbound(c, "1", "Oi")
        path = endpoint(c)
        c.put(path + "/handoff", json={"manual": True})
        q = {"text": "Certo!", "key": "A"}
        assert c.post(path + "/reply", json=dict(q, chatId="x")).status_code == 422
        assert (
            c.post(
                path + "/reply", json=q, headers={"Origin": "https://example.org"}
            ).status_code
            == 403
        )
        assert c.post(path + "/reply", json=dict(q, text=" ")).status_code == 400
        g.timeout = True
        assert c.post(path + "/reply", json=q).json()["delivery"] == "Incerto"
        assert c.post(path + "/reply", json=q).json()["duplicate"]
        assert (
            c.post(path + "/reply", json=dict(q, text="diferente")).status_code == 400
        )
        assert state(c)["threads"][0]["waiting"]
        g.exists = False
        assert (
            c.post(path + "/reply", json=dict(q, key="B")).json()["delivery"]
            == "Bloqueado"
        )
        g.exists = True
        g.account = "5511000000009"
        assert (
            c.post(path + "/reply", json=dict(q, key="C")).json()["delivery"]
            == "Bloqueado"
        )
        assert len(g.sent) == 2
