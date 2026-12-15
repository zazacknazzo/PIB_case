import hashlib
import json
import re
import sqlite3
import time
import unicodedata
import uuid
from contextlib import contextmanager

CATALOG = [
    ("AURA", "Fone Aura", 30000, 49900, 24, 2000, 500),
    ("PULSE", "Teclado Pulse", 22000, 35900, 16, 2000, 500),
    ("ORBIT", "Mouse Orbit", 11000, 19900, 42, 2000, 500),
    ("WAVE", "Caixa Wave", 38000, 62900, 12, 2000, 500),
]
ALIASES = {
    "AURA": r"fone[s]?|headphone[s]?|headset[s]?|aura",
    "PULSE": r"teclado|pulse",
    "ORBIT": r"mouse|orbit",
    "WAVE": r"caixa|wave|speaker",
}


def brl(v):
    return f"R$ {v / 100:.2f}".replace(".", ",")


def normalize(s):
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFKD", s.casefold())
            if not unicodedata.combining(c)
        ).split()
    )


def floor(p):
    d = 10000 - p["minimum"] - p["fee"]
    return (p["cost"] * 10000 + d - 1) // d


def gain(p, price):
    # Keep the percentage exact until formatting or booking an order in cents.
    return (price - p["cost"]) * 10000 - price * p["fee"]


class Sales:
    def __init__(self, path):
        self.path = path
        with self.db() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
            CREATE TABLE IF NOT EXISTS products(sku TEXT PRIMARY KEY,name,cost,price,stock,minimum,fee);
            CREATE TABLE IF NOT EXISTS talks(peer TEXT PRIMARY KEY,sku,offer,expires,qty,paused);
            CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY,k UNIQUE,peer,body,reply,engine,delivery,at,sku);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,at,kind,title,detail,sku,peer,metrics);
            CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,ref UNIQUE,at,peer,sku,qty,price,cost,gain,total,payment,charge,erp,remote);
            """)
            c.executemany(
                "INSERT OR IGNORE INTO products VALUES(?,?,?,?,?,?,?)", CATALOG
            )

    @contextmanager
    def db(self, write=False):
        c = sqlite3.connect(self.path, timeout=5)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA synchronous=FULL")
            if write:
                c.execute("BEGIN IMMEDIATE")
            with c:
                yield c
        finally:
            c.close()

    def state(self):
        with self.db() as c:

            def rows(q):
                return [dict(x) for x in c.execute(q)]

            products = rows("SELECT * FROM products ORDER BY rowid")
            for p in products:
                p["floor"] = floor(p)
            events = rows("SELECT * FROM events ORDER BY id DESC LIMIT 100")
            for e in events:
                e["metrics"] = json.loads(e["metrics"])
            return {
                "products": products,
                "orders": rows("SELECT * FROM orders ORDER BY id DESC"),
                "turns": rows(
                    "SELECT id,peer,body,reply,engine,delivery,at,sku FROM turns ORDER BY id DESC LIMIT 120"
                )[::-1],
                "talks": rows("SELECT * FROM talks"),
                "events": events,
            }

    def log(self, c, kind, title, detail, sku="", peer="", **metrics):
        c.execute(
            "INSERT INTO events VALUES(NULL,?,?,?,?,?,?,?)",
            (time.time(), kind, title, detail, sku, peer, json.dumps(metrics)),
        )

    def edit(self, sku, source="Painel", **changes):
        with self.db(True) as c:
            old = c.execute("SELECT * FROM products WHERE sku=?", (sku,)).fetchone()
            if not old:
                raise ValueError("Produto inexistente")
            p = dict(old)
            for k, v in changes.items():
                if (
                    k not in ("cost", "price", "stock", "minimum", "fee")
                    or type(v) != int
                    or not (0 if k in ("stock", "minimum", "fee") else 1)
                    <= v
                    <= 9999999
                ):
                    raise ValueError("Valor inválido")
                p[k] = v
            if p["minimum"] + p["fee"] >= 10000:
                raise ValueError("Taxas + margem devem ser menores que 100%")
            c.execute(
                "UPDATE products SET cost=:cost,price=:price,stock=:stock,minimum=:minimum,fee=:fee WHERE sku=:sku",
                p,
            )
            self.log(
                c,
                "edit",
                p["name"] + " atualizado",
                f"{source} · Custo {brl(p['cost'])} · Piso {brl(floor(old))} → {brl(floor(p))}",
                sku,
            )
            return floor(p)

    def turn(self, peer, key, body, ai=None):
        k = hashlib.sha256((peer + "|" + key).encode()).hexdigest()
        with self.db(True) as c:
            if c.execute("SELECT 1 FROM turns WHERE k=?", (k,)).fetchone():
                return {"duplicate": True}
            c.execute("INSERT OR IGNORE INTO talks VALUES(?,NULL,NULL,0,1,0)", (peer,))
            t = dict(c.execute("SELECT * FROM talks WHERE peer=?", (peer,)).fetchone())
            s = normalize(body).rstrip("!. ")
            if t["paused"] and s != "voltar":
                return {"ignored": True}
            engine = "Regras"
            if s in ("sair", "parar", "stop", "pare", "cancelar mensagens", "voltar"):
                t.update(paused=int(s != "voltar"), offer=None, qty=1)
                reply = (
                    "Atendimento pausado. Envie VOLTAR para retomar."
                    if t["paused"]
                    else "De volta! Qual produto você quer conhecer?"
                )
            else:
                reply, engine = self.decide(c, t, s, ai or {})
            c.execute(
                "UPDATE talks SET sku=:sku,offer=:offer,expires=:expires,qty=:qty,paused=:paused WHERE peer=:peer",
                t,
            )
            delivery = "Web" if peer == "web" else "Pendente"
            uid = c.execute(
                "INSERT INTO turns VALUES(NULL,?,?,?,?,?,?,?,?)",
                (k, peer, body, reply, engine, delivery, time.time(), t["sku"]),
            ).lastrowid
            return {
                "id": uid,
                "reply": reply,
                "engine": engine,
                "order": t.get("order"),
            }

    def decide(self, c, t, s, ai):
        peer = t["peer"]
        products = {p["sku"]: p for p in c.execute("SELECT * FROM products")}
        confirm = s in (
            "confirmo",
            "confirmo o pedido",
            "confirmo a compra",
            "pode fechar o pedido",
        )
        prior = t["offer"]
        t["offer"] = None
        if confirm and (not prior or time.time() > t["expires"]):
            return (
                "Não há proposta ativa. Me diga o produto e o valor para eu conferir de novo.",
                "Regras",
            )
        if s in ("cancelar", "desistir", "nao", "nao quero") or re.match(
            r"^(cancela|desisti|nao confirmo|nao quero|deixa pra la)", s
        ):
            t.update(qty=1, sku=None)
            return (
                "Tudo bem, deixei a negociação de lado. Nenhum pedido novo foi criado.",
                "Regras",
            )
        matched = [k for k, a in ALIASES.items() if re.search(r"\b(" + a + r")\b", s)]
        if len(matched) > 1:
            return (
                "Vamos por partes. Qual produto você quer negociar primeiro?",
                "Regras",
            )
        if matched and matched[0] != t["sku"]:
            t.update(sku=matched[0], qty=1)
            prior = None
        if (
            not confirm
            and not matched
            and not t["sku"]
            and not re.search(r"^(oi|ola|bom dia|boa tarde|boa noite|quanto|por)\b", s)
            and ai.get("sku") in products
        ):
            t.update(sku=ai["sku"], qty=1)
        if not confirm and (
            s in ("oi", "ola", "bom dia", "boa tarde", "boa noite")
            or not t["sku"]
            or re.search(r"\b(catalogo|opcoes|produtos)\b", s)
        ):
            items = " · ".join(
                p["name"] + " " + brl(p["price"])
                for p in products.values()
                if p["stock"] and p["price"] >= floor(p)
            )
            return (
                "Temos " + items + ". Qual te interessa?"
                if items
                else "Estamos sem produtos disponíveis."
            ), "Catálogo"
        p = products[t["sku"]]
        sku, name = p["sku"], p["name"]
        if not confirm:
            q = re.search(
                r"\b(\d{1,3})\s*(?:unidades?|unid|x\b|" + ALIASES[sku] + r")\b", s
            )
            if q:
                t["qty"] = int(q[1])
                s = s[: q.start()] + s[q.end() :]
            elif re.search(r"\b(duas|dois)\b", s):
                t["qty"] = 2
        qty = t["qty"]
        limit = floor(p)
        if qty < 1 or qty > p["stock"] or limit > p["price"]:
            t["qty"] = 1
            why = (
                f"Estoque disponível · {p['stock']} un."
                if limit <= p["price"]
                else "Piso acima da tabela"
            )
            self.log(c, "no", "Venda bloqueada", why, sku, peer)
            return (
                f"Tenho {p['stock']} un. de {name}. Quantas você quer?"
                if limit <= p["price"] and p["stock"]
                else f"{name} está indisponível no momento. Quer ver o catálogo?"
            ), "Regras"
        engine = "Regras"
        if confirm:
            price = prior
        else:
            numbers = re.findall(r"\d+(?:[.,]\d+)?", s)
            if (
                len(numbers) > 1
                or re.search(r"[-%]|\b(parcelas?|total|desconto de|a menos|mil)\b", s)
                or (numbers and not re.fullmatch(r"\d{1,6}([.,]\d{1,2})?", numbers[0]))
            ):
                return (
                    "Para evitar confusão, me diga só o preço por unidade em reais. Por exemplo, “por 450?”.",
                    "Regras",
                )
            if numbers:
                whole, _, dec = numbers[0].replace(",", ".").partition(".")
                price = int(whole) * 100 + int(dec.ljust(2, "0"))
                if not price:
                    return "Quanto você pode oferecer por unidade?", "Regras"
            elif (
                re.search(
                    r"desconto|melhor|menos|barato|minimo|negoci|abaixa|mais em conta",
                    s,
                )
                or ai.get("intent") == "discount"
            ):
                base = (
                    min(p["price"], prior)
                    if prior and t["expires"] >= time.time()
                    else p["price"]
                )
                price = max(limit, base * 95 // 100)
            elif (
                matched
                or q
                or ai.get("intent") == "quote"
                or re.search(r"preco|quanto|quero|comprar|valor", s)
            ):
                price = p["price"]
            else:
                return (
                    "Posso consultar preços ou avaliar uma oferta. Quanto você quer pagar por unidade?",
                    "Regras",
                )
            price = min(price, p["price"])
            engine = ai.get("engine", "Regras")
        unit_gain = gain(p, price)
        metrics = {
            "cost": p["cost"],
            "price": price,
            "floor": limit,
            "gain": (unit_gain + 5000) // 10000,
            "minimum": p["minimum"],
            "fee": p["fee"],
            "qty": qty,
        }
        margin = f"{unit_gain / (100 * price):.1f}%".replace(".", ",")
        desc = f"{name} · {brl(price)} · MC {margin} · Piso {brl(limit)}"
        lead = ai.get("lead", "") + " " if ai.get("lead") and not confirm else ""
        if price < limit:
            self.log(c, "no", "Oferta recusada", desc, sku, peer, **metrics)
            return (
                ("O valor mudou desde a proposta. " if confirm else lead)
                + f"Por {brl(price)} não consigo fechar. Posso fazer {name} por {brl(limit)} a unidade. Topa esse valor? Envie “por {brl(limit)}”.",
                engine,
            )
        total = price * qty
        if not confirm:
            t.update(offer=price, expires=time.time() + 600)
            self.log(c, "yes", "Proposta aprovada", desc, sku, peer, **metrics)
            return (
                lead
                + f"Consigo fechar {qty} × {name} a {brl(price)} por unidade. Total de {brl(total)}. Para concluir, responda CONFIRMO em até 10 minutos.",
                engine,
            )
        uid = c.execute(
            "INSERT INTO orders VALUES(NULL,?,?,?,?,?,?,?,?,?,'Pendente',NULL,'Local',NULL)",
            (
                uuid.uuid4().hex[:16],
                time.time(),
                peer,
                sku,
                qty,
                price,
                p["cost"],
                (unit_gain * qty + 5000) // 10000,
                total,
            ),
        ).lastrowid
        c.execute("UPDATE products SET stock=stock-? WHERE sku=?", (qty, sku))
        t["order"] = uid
        t["qty"] = 1
        self.log(
            c,
            "order",
            f"Pedido #{uid:04} confirmado",
            f"{qty} × {name} · {brl(total)} · Estoque atualizado",
            sku,
            peer,
            **metrics,
        )
        return (
            f"Pedido #{uid:04} confirmado! {qty} × {name}, total de {brl(total)}. Pagamento pendente. Este é um pedido de demonstração.",
            engine,
        )
