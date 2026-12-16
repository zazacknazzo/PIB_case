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
