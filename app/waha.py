"""Isolated NOWEB transport with account verification and delivery checks."""

import hashlib
import hmac
import re
import time

import httpx


def phone(value):
    matched = re.fullmatch(
        r"([1-9][0-9]{7,14})(?::[0-9]+)?@(?:c\.us|s\.whatsapp\.net)", str(value)
    )
    return matched[1] if matched else ""


class Waha:
    def __init__(self, env, transport):
        self.key = env.get("PIB_WAHA_KEY", "")
        self.secret = env.get("PIB_HOOK_SECRET", "")
        self.account = env.get("PIB_ACCOUNT", "")
        self.allow = set(env.get("PIB_ALLOWED", "").split(","))
        self.ready = (
            len(self.secret) >= 32
            and len(self.key) >= 32
            and self.account not in self.allow
            and all(
                re.fullmatch(r"[1-9][0-9]{7,14}", v)
                for v in self.allow | {self.account}
            )
        )
        self.transport = transport
        self.status = "Desativado"
        self.alias = {}

    async def api(self, method, path, **kw):
        async with httpx.AsyncClient(
            transport=self.transport, trust_env=False, timeout=6
        ) as c:
            r = await c.request(
                method,
                "http://127.0.0.1:3187/api/" + path,
                headers={"X-Api-Key": self.key},
                **kw,
            )
            r.raise_for_status()
            return r

    def peer(self, number):
        return "wa-" + hashlib.sha256((self.secret + number).encode()).hexdigest()[:10]

    def contact(self, peer):
        if self.ready:
            matches = [n for n in self.allow if self.peer(n) == peer]
            if len(matches) == 1:
                return matches[0]

    async def destination(self, n):
        # The browser only selects a conversation. Resolve the number server-side.
        if n not in self.allow or not await self.refresh():
            return
        try:
            info = (
                await self.api(
                    "GET",
                    "contacts/check-exists",
                    params={"session": "default", "phone": n},
                )
            ).json()
            chat = info.get("chatId")
            actual = phone(chat)
            if (
                info.get("numberExists") is True
                and actual
                and actual not in (self.account, self.alias.get(self.account))
                and actual in (n, self.alias.get(n))
            ):
                return chat
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            return

    async def verified(self, expected, actual):
        if not actual:
            return False
        if actual == expected:
            return True
        if expected not in self.alias:
            info = (
                await self.api(
                    "GET",
                    "contacts/check-exists",
                    params={"session": "default", "phone": expected},
                )
            ).json()
            if info.get("numberExists") is True:
                self.alias[expected] = phone(info.get("chatId")) or phone(
                    info.get("pn")
                )
        return actual == self.alias.get(expected)

    async def refresh(self, start=False):
        if not self.ready:
            return False
        try:
            try:
                info = (await self.api("GET", "sessions/default")).json()
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 404:
                    raise
                if start:
                    await self.api(
                        "POST",
                        "sessions",
                        json={
                            "name": "default",
                            "start": True,
                            "config": {
                                "noweb": {"store": {"enabled": True, "fullSync": False}}
                            },
                        },
                    )
                self.status = "Iniciando" if start else "Sem sessão"
                return False
            st = info["status"]
            if st == "WORKING":
                me = phone((info.get("me") or {}).get("id"))
                ok = await self.verified(self.account, me)
                self.status = "Conectado" if ok else "Conta bloqueada"
                return ok
            self.alias.clear()
            if start and st in ("STOPPED", "FAILED"):
                await self.api(
                    "POST",
                    "sessions/default/" + ("restart" if st == "FAILED" else "start"),
                )
                self.status = "Iniciando"
                return False
            self.status = {
                "SCAN_QR_CODE": "Aguardando QR",
                "STARTING": "Iniciando",
                "STOPPED": "Parado",
                "FAILED": "Falha",
            }.get(st, "Desconectado")
        except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
            self.status = "Indisponível"
        return False

    def auth(self, header):
        return self.ready and hmac.compare_digest(self.secret.encode(), header.encode())

    async def inbound(self, event):
        p = event.get("payload")
        if (
            event.get("event") != "message"
            or event.get("session") != "default"
            or not isinstance(p, dict)
        ):
            return
        raw = str(p.get("from"))
        body = p.get("body")
        key = p.get("id")
        stamp = p.get("timestamp")
        me = event.get("me") or {}
        if (
            not isinstance(me, dict)
            or p.get("fromMe") is not False
            or p.get("participant")
            or p.get("hasMedia")
            or not isinstance(key, str)
            or not 0 < len(key) <= 240
            or not isinstance(body, str)
            or not 0 < len(body.strip()) <= 700
            or type(stamp) not in (int, float)
            or abs(time.time() - stamp) > 180
            or not (phone(raw) or re.fullmatch(r"\d{5,24}@lid", raw))
        ):
            return
        if not await self.refresh() or not await self.verified(
            self.account, phone(me.get("id"))
        ):
            return
        actual = phone(raw)
        if raw.endswith("@lid"):
            lid = (await self.api("GET", "default/lids/" + raw)).json()
            if lid.get("lid") != raw:
                return
            actual = phone(lid.get("pn"))
        for n in sorted(self.allow):
            if actual != phone(me.get("id")) and await self.verified(n, actual):
                return n, raw, key.removeprefix("false_" + raw + "_"), body.strip()

    async def send(self, n, chat, reply):
        if n not in self.allow or not await self.refresh():
            return "Bloqueado"
        try:
            stamp = time.time()
            data = (
                await self.api(
                    "POST",
                    "sendText",
                    json={
                        "session": "default",
                        "chatId": chat,
                        "text": reply,
                        "linkPreview": False,
                    },
                )
            ).json()
            if (
                isinstance(data, dict)
                and data.get("id")
                and data.get("fromMe", True) is True
                and data.get("to") in (None, chat)
            ):
                return "Aceito pelo WAHA"
            key = data.get("key") or {}
            remote = key.get("remoteJid")
            if (
                key.get("id")
                and key.get("fromMe") is True
                and (remote == chat or phone(remote) == n)
            ):
                return "Aceito pelo WAHA"
            if chat.endswith("@lid") or phone(chat):
                history = (
                    await self.api(
                        "GET",
                        f"default/chats/{chat}/messages",
                        params={"limit": 5, "downloadMedia": "false"},
                    )
                ).json()
                if any(
                    m.get("fromMe") is True
                    and m.get("body") == reply
                    and m["timestamp"] >= stamp - 1
                    for m in history
                ):
                    return "Aceito pelo WAHA"
        except (httpx.HTTPError, ValueError, AttributeError, KeyError, TypeError):
            pass
        return "Incerto"
