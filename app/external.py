"""Optional integrations. Never retry an ambiguous creation."""

import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation

import httpx
from fastapi import HTTPException

from . import finance
from .agenda import now

ERRORS = (
    httpx.HTTPError,
    KeyError,
    TypeError,
    ValueError,
    InvalidOperation,
    AttributeError,
)


def cents(v):
    d = Decimal(str(v)) * 100
    if not d.is_finite() or d != d.to_integral_value():
        raise ValueError()
    return int(d)


class External:
    def __init__(self, sales, env, transport):
        self.sales, self.env, self.transport = sales, env, transport
        self.asaas = bool(env.get("PIB_ASAAS_KEY") and env.get("PIB_ASAAS_CUSTOMER"))
        self.omie = bool(
            env.get("PIB_OMIE_TEST") == "true"
            and env.get("PIB_OMIE_KEY")
            and env.get("PIB_OMIE_SECRET")
        )

    async def request(self, method, url, **kw):
        async with httpx.AsyncClient(
            timeout=8, trust_env=False, transport=self.transport
        ) as client:
            r = await client.request(method, url, **kw)
            return r.raise_for_status().json()

    async def pay(self, uid):
        if not self.asaas:
            raise HTTPException(409, "Sandbox não configurado.")
        with self.sales.db(True) as c:
            o = finance.booking(c, uid)
            if o["payment"] == "Recebido":
                return
            if o["status"] == "Cancelado" or o["payment"] in ("Simulado", "Estornado"):
                raise ValueError("Cobrança indisponível.")
            if not o["charge"]:
                if o["payment"] != "Pendente":
                    raise HTTPException(409, "Confira a cobrança no sandbox.")
                c.execute("UPDATE bookings SET payment='Gerando' WHERE id=?", (uid,))
        base = "https://api-sandbox.asaas.com/v3/payments"
        headers = {
            "access_token": self.env["PIB_ASAAS_KEY"],
            "User-Agent": "OpriaPIB/1.0",
        }
        customer = self.env["PIB_ASAAS_CUSTOMER"]
        try:
            if o["charge"]:
                row = await self.request(
                    "GET", base + "/" + o["charge"], headers=headers
                )
            else:
                row = await self.request(
                    "POST",
                    base,
                    headers=headers,
                    json={
                        "customer": customer,
                        "billingType": "PIX",
                        "value": o["price"] / 100,
                        "externalReference": o["ref"],
                        "dueDate": str(now().date() + timedelta(days=1)),
                    },
                )
            if (
                row["customer"] != customer
                or row["externalReference"] != o["ref"]
                or row["billingType"] != "PIX"
                or cents(row["value"]) != o["price"]
                or not re.fullmatch(r"pay_[a-zA-Z0-9_]+", row["id"])
                or o["charge"]
                and row["id"] != o["charge"]
                or row.get("deleted")
                or not row.get("status")
            ):
                raise ValueError()
            paid = o["charge"] and row["status"] == "RECEIVED"
            checkout = None
            if not paid:
                try:
                    pix = await self.request(
                        "GET", base + "/" + row["id"] + "/pixQrCode", headers=headers
                    )
                    checkout = pix.get("payload")
                except ERRORS:
                    pass
            with self.sales.db(True) as c:
                if c.execute(
                    "SELECT 1 FROM bookings WHERE charge=? AND id!=?", (row["id"], uid)
                ).fetchone():
                    raise ValueError()
                if finance.booking(c, uid)["payment"] == "Recebido":
                    return
                c.execute(
                    "UPDATE bookings SET charge=?,checkout=?,payment='Sandbox · conferir' WHERE id=?",
                    (row["id"], checkout, uid),
                )
                if paid:
                    finance.action(c, uid, "received")
        except ERRORS:
            with self.sales.db(True) as c:
                c.execute(
                    "UPDATE bookings SET payment='Conferir no Asaas' WHERE id=? AND payment!='Recebido'",
                    (uid,),
                )
            raise HTTPException(
                502, "Cobrança não validada. Verifique no Asaas Sandbox."
            )

    async def service(self, code: int):
        """Read-only inspection of a provisioned test service."""
        if not self.omie or code <= 0:
            raise HTTPException(409, "Configure a empresa de teste Omie.")
        try:
            data = await self.request(
                "POST",
                "https://app.omie.com.br/api/v1/servicos/servico/",
                json={
                    "app_key": self.env["PIB_OMIE_KEY"],
                    "app_secret": self.env["PIB_OMIE_SECRET"],
                    "call": "ConsultarCadastroServico",
                    "param": [{"nCodServ": code}],
                },
            )
            if data["intListar"]["nCodServ"] != code:
                raise ValueError()
            return {
                "name": data["cabecalho"]["cDescricao"],
                "price": cents(data["cabecalho"]["nPrecoUnit"]),
            }
        except ERRORS:
            raise HTTPException(502, "Não foi possível verificar o serviço no Omie.")

    async def project(self, uid: int):
        """One-way, transparent test projection. No external write controls Ópria."""
        from datetime import datetime
        from urllib.parse import quote

        from .agenda import ZONE

        cal = self.env.get("PIB_GOOGLE_CALENDAR", "")
        if (
            self.env.get("PIB_GOOGLE_TEST") != "true"
            or not self.env.get("PIB_GOOGLE_TOKEN")
            or not cal.endswith("@group.calendar.google.com")
        ):
            raise HTTPException(
                409, "Configure somente um calendário secundário de teste."
            )
        with self.sales.db() as c:
            b = finance.booking(c, uid)
            if b["status"] != "Agendado":
                raise ValueError("Escolha um agendamento ativo.")
        start = datetime.fromisoformat(b["day"]).replace(tzinfo=ZONE) + timedelta(
            minutes=b["start"]
        )
        end = start + timedelta(minutes=b["duration"])
        base = "https://www.googleapis.com/calendar/v3/"
        headers = {"Authorization": "Bearer " + self.env["PIB_GOOGLE_TOKEN"]}
        url = base + "calendars/" + quote(cal, safe="") + "/events"
        event = {
            "id": b["ref"],
            "summary": f"Ópria · cópia de teste A{uid}",
            "transparency": "transparent",
            "start": {"dateTime": start.isoformat()},
            "end": {"dateTime": end.isoformat()},
            "visibility": "private",
            "reminders": {"useDefault": False},
        }
        try:
            result = await self.request(
                "POST",
                base + "freeBusy",
                headers=headers,
                json={
                    "timeMin": start.isoformat(),
                    "timeMax": end.isoformat(),
                    "items": [{"id": cal}],
                },
            )
            schedule = result["calendars"][cal]
            if schedule.get("errors") or schedule["busy"] != []:
                raise HTTPException(
                    409, "Agenda de teste indisponível. Nenhuma cópia criada."
                )
            try:
                data = await self.request(
                    "POST",
                    url,
                    headers=headers,
                    json=event,
                    params={"sendUpdates": "none"},
                )
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 409:
                    raise
                data = await self.request("GET", url + "/" + b["ref"], headers=headers)
            if (
                data["id"] != event["id"]
                or data["status"] != "confirmed"
                or data["transparency"] != "transparent"
                or datetime.fromisoformat(data["start"]["dateTime"]) != start
                or datetime.fromisoformat(data["end"]["dateTime"]) != end
            ):
                raise ValueError()
            return {"snapshot": True}
        except ERRORS:
            raise HTTPException(
                502, "Cópia não confirmada. Confira no calendário de teste."
            )
