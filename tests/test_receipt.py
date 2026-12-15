import asyncio

import httpx

from app.waha import Waha


def test_noweb_null_to():
    def handler(r):
        if r.method == "GET":
            return httpx.Response(
                200, json={"status": "WORKING", "me": {"id": "5511000000000@c.us"}}
            )
        return httpx.Response(
            201, json={"id": "true_12345@lid_X", "fromMe": True, "to": None}
        )

    env = {
        "PIB_ALLOWED": "5511000000001",
        "PIB_ACCOUNT": "5511000000000",
        "PIB_WAHA_KEY": "a" * 64,
        "PIB_HOOK_SECRET": "b" * 64,
    }
    wa = Waha(env, httpx.MockTransport(handler))
    assert (
        asyncio.run(wa.send("5511000000001", "12345@lid", "oi")) == "Aceito pelo WAHA"
    )


def test_noweb_nested_key():
    def handler(r):
        if r.method == "GET":
            return httpx.Response(
                200, json={"status": "WORKING", "me": {"id": "5511000000000@c.us"}}
            )
        return httpx.Response(
            201, json={"key": {"remoteJid": "12345@lid", "fromMe": True, "id": "A1"}}
        )

    env = {
        "PIB_ALLOWED": "5511000000001",
        "PIB_ACCOUNT": "5511000000000",
        "PIB_WAHA_KEY": "a" * 64,
        "PIB_HOOK_SECRET": "b" * 64,
    }
    wa = Waha(env, httpx.MockTransport(handler))
    assert (
        asyncio.run(wa.send("5511000000001", "12345@lid", "oi")) == "Aceito pelo WAHA"
    )
