import json

import httpx
from fastapi.testclient import TestClient

from tests.legacy.main import create


def test_contracts(tmp_path):
    receipt = {}
    posts = []

    def handler(r):
        if r.url.host == "api.openai.com":
            assert not json.loads(r.content)["store"]
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": json.dumps(
                                        {
                                            "sku": "AURA",
                                            "intent": "quote",
                                            "tone": "direct",
                                        }
                                    ),
                                }
                            ],
                        }
                    ],
                },
            )
        if r.url.host == "app.omie.com.br":
            data = json.loads(r.content)
            if data["call"] == "ConsultarProduto":
                return httpx.Response(
                    200, json={"codigo_produto": 7, "valor_unitario": 510}
                )
            assert (
                data["call"] == "IncluirPedido"
                and data["param"][0]["det"][0]["produto"]["valor_unitario"] == 450
            )
            posts.append("omie")
            return httpx.Response(200, json={"codigo_pedido": 99, "codigo_status": "0"})
        assert r.url.host == "api-sandbox.asaas.com"
        if r.method == "POST":
            posts.append("pix")
            receipt.update(json.loads(r.content), id="pay_example", status="PENDING")
        return httpx.Response(200, json=receipt)

    env = {
        "PIB_" + k: v
        for k, v in {
            "OPENAI_KEY": "only-test",
            "ASAAS_KEY": "sandbox-test",
            "ASAAS_CUSTOMER": "cus_test",
            "OMIE_TEST": "true",
            "OMIE_KEY": "test",
            "OMIE_SECRET": "test",
            "OMIE_CUSTOMER": "1",
            "OMIE_ACCOUNT": "2",
            "OMIE_CATEGORY": "demo",
            "OMIE_SKUS": "AURA=7",
        }.items()
    }
    with TestClient(
        create(tmp_path / "a.db", env, httpx.MockTransport(handler)),
        base_url="http://127.0.0.1:8791",
    ) as c:
        assert c.post("/api/omie", json={}).is_success

        def state():
            return c.get("/api/state").json()

        assert state()["products"][0]["price"] == 51000
        assert (
            c.post("/api/chat", json={"key": "1", "text": "Fone por 450"}).json()[
                "engine"
            ]
            == "OpenAI"
        )
        c.post("/api/chat", json={"key": "2", "text": "confirmo"})
        assert state()["orders"][0]["erp"] == "Omie #99"
        assert posts == ["omie", "pix"]
        receipt.update(status="RECEIVED", value=100)
        assert c.post("/api/orders/1/pay", json={}).is_error
        assert state()["orders"][0]["payment"] != "Recebido"
        receipt.update(value=450)
        for _ in range(2):
            assert c.post("/api/orders/1/pay", json={}).is_success
        assert state()["orders"][0]["payment"] == "Recebido"
        assert posts == ["omie", "pix"]
