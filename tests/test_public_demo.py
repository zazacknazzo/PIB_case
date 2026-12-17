import httpx
from fastapi.testclient import TestClient

from app.main import create
from app.public_demo import Demo
from tests.desk import ENV


def test_private_pairing(tmp_path):
    def gateway(req):
        if req.url.path.endswith("/auth/qr"):
            return httpx.Response(200, content=b"\x89PNG-test")
        return httpx.Response(200, json={"status": "SCAN_QR_CODE"})

    app = create(tmp_path / "private.db", ENV, httpx.MockTransport(gateway))
    with TestClient(app, base_url="http://127.0.0.1:8791") as client:
        assert client.get("/api/state").json()["canPair"]
        assert client.post("/api/pair", json={}).json()["status"] == "Aguardando QR"
        qr = client.get("/api/qr")
        assert qr.content == b"\x89PNG-test"
        assert qr.headers["cache-control"] == "no-store"


def test_visitors():
    app = Demo("demo.test")
    url = "https://demo.test"
    a, b = [TestClient(app, base_url=url, headers={"origin": url}) for _ in range(2)]
    for client in (a, b):
        client.get("/")
        assert not client.get("/api/state").json()["canPair"]
        for path in ("/api/qr", "/parear", "/api/pair", "/api/waha"):
            assert client.get(path).status_code == 403
    initial = b.get("/api/state").json()["money"]["bills"]
    assert a.post(
        "/api/expenses", json={"title": "Teste", "amount": 100, "key": "test"}
    ).is_success
    assert a.get("/api/state").json()["money"]["bills"] == initial + 100
    assert b.get("/api/state").json()["money"]["bills"] == initial


def test_pitch_and_reset():
    url = "https://demo.test"
    app = Demo("demo.test")
    client = TestClient(app, base_url=url, headers={"origin": url})
    client.get("/")

    def state():
        return client.get("/api/state").json()

    def limit():
        return client.post(
            "/api/credit",
            json={"debt": 50000, "months": 12, "rate": 180, "stress": 1000},
        ).json()["stress"]["value"]

    initial = state()
    for path in [
        "/api/bookings/1/pix",
        "/api/conversations/web/reply",
        "/api/waha",
        "/api/services/new",
        "/api/pair",
    ]:
        assert client.post(path, json={}).status_code == 403
    assert (
        client.post(
            "/api/reset", json={}, headers={"origin": "https://example.org"}
        ).status_code
        == 403
    )
    for i, text in enumerate(
        [
            "Limpeza de pele amanhã às 14h",
            "Você consegue melhorar esse preço?",
            "Quais horários estão disponíveis?",
            "Quero confirmar meu agendamento.",
        ]
    ):
        result = client.post("/api/chat", json={"key": str(i), "text": text}).json()
        if i == 2:
            assert "Qual você prefere" in result["reply"]
    assert result["order"]
    assert state()["money"]["due"] == initial["money"]["due"] + 17100
    assert state()["money"]["net"] == initial["money"]["net"]
    old = limit()
    service = next(s for s in initial["services"] if s["sku"] == "PELE")
    del service["sku"], service["floor"]
    service["cost"] += 500
    assert client.put("/api/services/PELE", json=service).is_success
    assert limit() < old
    assert client.post("/api/reset", json={}).is_success
    assert state()["money"] == initial["money"]
    assert not state()["turns"]
    next(iter(app.sessions.values())).last -= 1801
    assert client.get("/api/state").status_code == 401


def test_rate_and_body_limits():
    url = "https://demo.test"
    app = Demo("demo.test")
    client = TestClient(app, base_url=url, headers={"origin": url})
    client.get("/")
    assert client.post("/api/chat", json={"text": "x" * 8200}).status_code == 413
    for _ in range(120):
        assert client.post("/api/chat", json={}).status_code == 422
    assert client.get("/api/state").status_code == 429
    assert client.post("/api/reset", json={}).status_code == 429
