"""Only explicitly provisioned test accounts. No writes retried on ambiguous outcomes."""

import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import httpx
from fastapi import HTTPException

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

        def configured(*keys):
            return all(env.get("PIB_" + k) for k in keys)

        self.asaas = configured("ASAAS_KEY", "ASAAS_CUSTOMER")
        self.skus = dict(re.findall(r"([A-Z]+)=(\d+)", env.get("PIB_OMIE_SKUS", "")))
        self.omie = bool(
            self.skus
            and env.get("PIB_OMIE_TEST") == "true"
            and configured(
                "OMIE_KEY",
                "OMIE_SECRET",
                "OMIE_CUSTOMER",
                "OMIE_ACCOUNT",
                "OMIE_CATEGORY",
            )
        )

    async def request(self, method, url, **kw):
        async with httpx.AsyncClient(
            timeout=10, trust_env=False, transport=self.transport
        ) as client:
            r = await client.request(method, url, **kw)
            return r.raise_for_status().json()

    async def rpc(self, service, call, param):
        data = await self.request(
            "POST",
            "https://app.omie.com.br/api/v1/" + service + "/",
            json={
                "app_key": self.env["PIB_OMIE_KEY"],
                "app_secret": self.env["PIB_OMIE_SECRET"],
                "call": call,
                "param": [param],
            },
        )
        if "faultstring" in data:
            raise ValueError()
        return data

    async def pull(self):
        if not self.omie:
            raise HTTPException(409, "Omie de teste não configurado")
        updates = {}
        try:
            for sku, code in self.skus.items():
                row = await self.rpc(
                    "geral/produtos", "ConsultarProduto", {"codigo_produto": int(code)}
                )
                if str(row["codigo_produto"]) != code or row.get("inativo") == "S":
                    raise ValueError()
                updates[sku] = cents(row["valor_unitario"])
            for sku, v in updates.items():
                self.sales.edit(sku, source="Omie", price=v)
        except ERRORS:
            raise HTTPException(
                502, "Erro de importação. Confira os códigos e o app de teste."
            )
        return updates

    def log(self, c, o, title, status):
        self.sales.log(
            c, "sync", title, f"Pedido #{o['id']:04} · {status}", o["sku"], o["peer"]
        )

    async def export(self, uid):
        if not self.omie:
            return
        with self.sales.db(True) as c:
            o = c.execute(
                "SELECT * FROM orders WHERE id=? AND erp='Local'", (uid,)
            ).fetchone()
            if not o:
                return
            c.execute("UPDATE orders SET erp='Em envio' WHERE id=?", (uid,))
        status = "Verificar no Omie"
        code = None
        try:
            env = self.env
            today = date.today().strftime("%d/%m/%Y")
            payload = {
                "cabecalho": {
                    "codigo_cliente": int(env["PIB_OMIE_CUSTOMER"]),
                    "codigo_pedido_integracao": o["ref"],
                    "data_previsao": today,
                    "etapa": "10",
                    "codigo_parcela": "999",
                    "quantidade_itens": 1,
                },
                "det": [
                    {
                        "ide": {"codigo_item_integracao": o["ref"]},
                        "produto": {
                            "codigo_produto": int(self.skus[o["sku"]]),
                            "quantidade": o["qty"],
                            "valor_unitario": o["price"] / 100,
                        },
                    }
                ],
                "frete": {"modalidade": "9"},
                "informacoes_adicionais": {
                    "codigo_categoria": env["PIB_OMIE_CATEGORY"],
                    "codigo_conta_corrente": int(env["PIB_OMIE_ACCOUNT"]),
                    "consumidor_final": "S",
                    "enviar_email": "N",
                },
                "lista_parcelas": {
                    "parcela": [
                        {
                            "data_vencimento": today,
                            "numero_parcela": 1,
                            "percentual": 100,
                            "valor": o["total"] / 100,
                        }
                    ]
                },
            }
            row = await self.rpc("produtos/pedido", "IncluirPedido", payload)
            if (
                str(row.get("codigo_status", "0")) == "0"
                and int(row["codigo_pedido"]) > 0
            ):
                code = str(row["codigo_pedido"])
                status = "Omie #" + code
        except ERRORS:
            pass
        with self.sales.db(True) as c:
            c.execute(
                "UPDATE orders SET erp=?,remote=? WHERE id=?", (status, code, uid)
            )
            self.log(c, o, "ERP de teste", status)

    async def pay(self, uid):
        with self.sales.db(True) as c:
            o = c.execute("SELECT * FROM orders WHERE id=?", (uid,)).fetchone()
            if not o:
                raise HTTPException(404, "Pedido inexistente")
            if o["payment"] in ("Recebido", "Simulado"):
                return
            if not self.asaas:
                if o["charge"] or o["payment"] != "Pendente":
                    raise HTTPException(409, "Restaure a configuração Asaas")
                c.execute("UPDATE orders SET payment='Simulado' WHERE id=?", (uid,))
                self.log(c, o, "Baixa simulada", "Sem movimentação financeira")
                return
            if not o["charge"]:
                if o["payment"] != "Pendente":
                    raise HTTPException(
                        409,
                        "Confira a cobrança no sandbox antes de qualquer nova tentativa.",
                    )
                c.execute("UPDATE orders SET payment='Gerando' WHERE id=?", (uid,))
        base = "https://api-sandbox.asaas.com/v3/payments"
        headers = {
            "access_token": self.env["PIB_ASAAS_KEY"],
            "User-Agent": "NexoPIB/1.0",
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
                        "value": o["total"] / 100,
                        "externalReference": o["ref"],
                        "dueDate": str(date.today() + timedelta(days=1)),
                    },
                )
            if (
                row["customer"] != customer
                or row["externalReference"] != o["ref"]
                or cents(row["value"]) != o["total"]
                or not re.fullmatch(r"pay_[a-zA-Z0-9_]+", row["id"])
                or o["charge"]
                and row["id"] != o["charge"]
            ):
                raise ValueError()
            status = (
                "Recebido"
                if row["status"] in ("RECEIVED", "CONFIRMED")
                else "Sandbox · " + str(row["status"])
            )
        except ERRORS:
            with self.sales.db(True) as c:
                if not o["charge"]:
                    c.execute(
                        "UPDATE orders SET payment='Verificar no Asaas' WHERE id=?",
                        (uid,),
                    )
                self.log(c, o, "Asaas Sandbox", "Conferência necessária")
            raise HTTPException(
                502, "Cobrança não validada. Verifique no Asaas Sandbox."
            )
        with self.sales.db(True) as c:
            if c.execute(
                "UPDATE orders SET charge=?,payment=? WHERE id=? AND payment!='Recebido'",
                (row["id"], status, uid),
            ).rowcount:
                self.log(c, o, "Asaas Sandbox", status)
