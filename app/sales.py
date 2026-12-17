import hashlib
import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from . import credit_data, finance
from .agenda import free, hm, now, parse
from .reception import Brief, confirm, control, hour, select_slot, suggest, when
from .reception import folded as normalize

CATALOG = [
    ("PELE", "Limpeza de pele", "Clara", 60, 18000, 4500, 2500, 2500),
    ("SOBR", "Design de sobrancelhas", "Bia", 30, 8500, 1200, 2000, 3000),
    ("MASS", "Massagem relaxante", "Clara", 60, 22000, 4000, 3000, 2500),
]
ALIASES = {
    "PELE": r"limpeza|pele|facial",
    "SOBR": r"sobrancelhas?|design",
    "MASS": r"massagem|massagens|relaxante",
}


def brl(v):
    return f"R$ {v / 100:.2f}".replace(".", ",")


def floor(p):
    d = 10000 - p["minimum"] - p["fee"]
    if d <= 0:
        raise ValueError("Taxas e margem devem somar menos de 100%.")
    return (p["cost"] * 10000 + d - 1) // d


def gain(p, price):
    # Keep the percentage exact until formatting or booking an order in cents.
    return (price - p["cost"]) * 10000 - price * p["fee"]


class Sales:
    def __init__(self, path, seed=True):
        self.path = path
        with self.db() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(Path(__file__).with_name("schema.sql").read_text())
        with self.db(True) as c:
            if c.execute("INSERT OR IGNORE INTO demo VALUES(1)").rowcount:
                c.executemany("INSERT INTO services VALUES(?,?,?,?,?,?,?,?)", CATALOG)
                if seed:
                    self.seed(c)
            if seed:
                credit_data.seed(c)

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

    def seed(self, c):
        sv = list(c.execute("SELECT * FROM services"))
        today = now().date()
        for i in range(1, min(8, today.day)):
            for j, m in enumerate([540, 690, 840, 960]):
                day = today - timedelta(days=i)
                at = (
                    now()
                    .replace(
                        year=day.year,
                        month=day.month,
                        day=day.day,
                        hour=m // 60,
                        minute=m % 60,
                    )
                    .isoformat()
                )
                p = sv[(i + j) % 3]
                uid = self.book(c, "demo", p, day, m, p["price"], at)
                finance.action(c, uid, "done", at)
                if (i, j) != (1, 1):
                    finance.action(c, uid, "simulate", at)
                finance.settle(c, uid, at)
        for j, m in enumerate([570, 660, 810, 900, 990]):
            p = sv[j % 3]
            uid = self.book(c, "demo", p, today, m, p["price"])
            if now().hour * 60 + now().minute >= m + p["duration"]:
                finance.action(c, uid, "done")
                finance.action(c, uid, "simulate")
        uid = finance.expense(c, "rent", "Aluguel da sala", 98000)
        finance.settle(c, uid)
        finance.expense(c, "light", "Energia elétrica", 16850)

    def state(self):
        with self.db() as c:
            c.execute("BEGIN")

            def rows(q):
                return [dict(r) for r in c.execute(q)]

            return dict(
                today=now().date().isoformat(),
                monthlyDebt=credit_data.latest_debt(c, now().date()),
                minute=now().hour * 60 + now().minute,
                services=[
                    dict(r, floor=floor(r)) for r in c.execute("SELECT * FROM services")
                ],
                offers=[
                    dict(r, floor=floor(r))
                    for r in c.execute(
                        """SELECT t.peer,t.day,t.start,t.offer,s.* FROM talks t JOIN services s ON s.sku=t.sku
                WHERE t.offer IS NOT NULL AND t.expires>? ORDER BY t.expires DESC""",
                        (time.time(),),
                    )
                ],
                bookings=rows("SELECT * FROM bookings ORDER BY day DESC,start DESC"),
                threads=rows(
                    """SELECT t.peer,t.paused,h.peer IS NOT NULL AS manual,
                    (last.engine='Cliente' OR last.delivery IN ('Bloqueado','Incerto','Pendente'))
                    AND NOT t.paused AND h.peer IS NOT NULL AS waiting
                    FROM talks t LEFT JOIN handoffs h ON h.peer=t.peer
                    JOIN (SELECT peer,MIN(id) first_id,MAX(id) last_id FROM turns GROUP BY peer) r ON r.peer=t.peer
                    JOIN turns last ON last.id=r.last_id ORDER BY first_id"""
                ),
                turns=rows(
                    """SELECT id,peer,body,reply,engine,delivery,at,sku FROM
                    (SELECT *,row_number() OVER (PARTITION BY peer ORDER BY id DESC) AS rn FROM turns)
                    WHERE rn<=120 ORDER BY id DESC"""
                )[::-1],
                **finance.report(c),
            )

    def edit(self, sku, values):
        with self.db(True) as c:
            if not sku:
                sku = uuid.uuid4().hex[:12]
            elif not c.execute("SELECT 1 FROM services WHERE sku=?", (sku,)).fetchone():
                raise ValueError("Serviço inexistente.")
            p = dict(values, sku=sku)
            for k in ("name", "staff"):
                v = " ".join(p[k].split())
                p[k] = next(
                    (
                        x[0]
                        for x in c.execute(f"SELECT {k} FROM services")
                        if normalize(x[0]) == normalize(v)
                    ),
                    v,
                )
                if not v:
                    raise ValueError("Preencha o nome e o profissional.")
            limit = floor(p)
            try:
                c.execute(
                    """INSERT INTO services VALUES(:sku,:name,:staff,:duration,:price,:cost,:fee,:minimum)
                    ON CONFLICT(sku) DO UPDATE SET name=:name,staff=:staff,duration=:duration,
                    price=:price,cost=:cost,fee=:fee,minimum=:minimum""",
                    p,
                )
            except sqlite3.IntegrityError:
                raise ValueError("Esse serviço já existe.")
            return {"sku": sku, "floor": limit}

    def book(self, c, peer, p, day, m, price, at=None):
        data = dict(
            p,
            ref=uuid.uuid4().hex,
            created=at or now().isoformat(),
            peer=peer,
            day=day.isoformat(),
            start=m,
            agreed=price,
            gain=(gain(p, price) + 4999) // 10000,
        )
        uid = c.execute(
            """INSERT INTO bookings VALUES(NULL,:ref,:created,:peer,:sku,:name,:staff,:day,:start,
            :duration,:agreed,:cost,:fee,:minimum,:price,:gain,'Agendado','Pendente',NULL,NULL)""",
            data,
        ).lastrowid
        finance.post(c, "A receber", f"A{uid}", p["name"], price, at)
        return uid

    def _talk(self, c, peer):
        row = c.execute("SELECT * FROM talks WHERE peer=?", (peer,)).fetchone()
        t = (
            dict(row)
            if row
            else {
                "peer": peer,
                "sku": None,
                "day": None,
                "start": None,
                "offer": None,
                "expires": 0,
                "paused": 0,
                "terms": None,
            }
        )
        choice = c.execute(
            "SELECT slots FROM suggestions WHERE peer=?", (peer,)
        ).fetchone()
        t["choices"] = (
            json.loads(choice[0])
            if choice and (t["expires"] or 0) > time.time()
            else []
        )
        return t

    def handoff(self, peer, manual):
        with self.db(True) as c:
            t = c.execute("SELECT paused FROM talks WHERE peer=?", (peer,)).fetchone()
            if not t or (manual and t[0]):
                raise ValueError("Conversa indisponível ou pausada pelo cliente.")
            if manual:
                changed = c.execute("INSERT OR IGNORE INTO handoffs VALUES(?)", (peer,))
            else:
                changed = c.execute("DELETE FROM handoffs WHERE peer=?", (peer,))
            if changed.rowcount:
                c.execute("DELETE FROM suggestions WHERE peer=?", (peer,))
                c.execute(
                    """UPDATE talks SET offer=NULL,sku=NULL,day=NULL,start=NULL,
                    terms=NULL,expires=0 WHERE peer=?""",
                    (peer,),
                )

    def operator_reply(self, peer, key, text):
        k = hashlib.sha256(("operator|" + peer + "|" + key).encode()).hexdigest()
        with self.db(True) as c:
            prev = c.execute(
                "SELECT reply,delivery FROM turns WHERE k=?", (k,)
            ).fetchone()
            if prev:
                if prev["reply"] != text:
                    raise ValueError("Esta mensagem já foi processada com outro texto.")
                return {"duplicate": True, "delivery": prev["delivery"]}
            if not c.execute(
                """SELECT 1 FROM talks JOIN handoffs USING(peer)
                   WHERE peer=? AND paused=0""",
                (peer,),
            ).fetchone():
                raise ValueError("Assuma uma conversa ativa antes de responder.")
            delivery = "Web" if peer == "web" else "Pendente"
            uid = c.execute(
                """INSERT INTO turns(k,peer,body,reply,engine,delivery,at)
                         VALUES(?,?,'',?,'Equipe',?,?)""",
                (k, peer, text, delivery, time.time()),
            ).lastrowid
            return {"id": uid, "delivery": delivery}

    def preview(self, peer, body, ai):
        # Build a read-only brief. Never hold SQLite open during model generation.
        s = normalize(body).rstrip("!. ")
        if control(s):
            return
        with self.db() as c:
            c.execute("PRAGMA query_only=ON")
            t = self._talk(c, peer)
            if t["paused"]:
                return
            self.decide(c, t, s, ai)
            return t.get("brief")

    def turn(self, peer, key, body, ai=None, generated=None):
        k = hashlib.sha256((peer + "|" + key).encode()).hexdigest()
        with self.db(True) as c:
            if c.execute("SELECT 1 FROM turns WHERE k=?", (k,)).fetchone():
                return {"duplicate": True}
            c.execute("INSERT OR IGNORE INTO talks(peer) VALUES(?)", (peer,))
            t = self._talk(c, peer)
            s = normalize(body).rstrip("!. ")
            if t["paused"] and s != "voltar":
                return {"ignored": True}
            opt = s in ("sair", "parar", "stop", "pare", "cancelar mensagens", "voltar")
            if c.execute("SELECT 1 FROM handoffs WHERE peer=?", (peer,)).fetchone():
                if opt:
                    c.execute(
                        "UPDATE talks SET paused=? WHERE peer=?",
                        (int(s != "voltar"), peer),
                    )
                uid = c.execute(
                    """INSERT INTO turns(k,peer,body,reply,engine,delivery,at)
                    VALUES(?,?,?,'','Cliente','Recebida',?)""",
                    (k, peer, body, time.time()),
                ).lastrowid
                return {"id": uid, "reply": "", "engine": "Cliente"}
            engine = (ai or {}).get("engine", "Regras")
            if opt:
                t.update(
                    paused=int(s != "voltar"),
                    offer=None,
                    sku=None,
                    day=None,
                    start=None,
                    terms=None,
                )
                reply = (
                    "Atendimento pausado. Envie VOLTAR para retomar."
                    if t["paused"]
                    else "De volta! Como posso te ajudar?"
                )
            else:
                reply = self.decide(c, t, s, ai or {})
                # Recheck the brief, including slots and price, under the write lock.
                if (
                    generated
                    and t.get("brief") == generated[0]
                    and generated[0] is not None
                ):
                    _, reply, engine = generated
            c.execute("DELETE FROM suggestions WHERE peer=?", (peer,))
            if t.get("next_slots"):
                c.execute(
                    "INSERT INTO suggestions VALUES(?,?)",
                    (peer, json.dumps(t["next_slots"])),
                )
            c.execute(
                """UPDATE talks SET sku=:sku,day=:day,start=:start,offer=:offer,
                expires=:expires,terms=:terms,paused=:paused WHERE peer=:peer""",
                t,
            )
            label = (
                engine
                if generated and engine == generated[2]
                else (ai or {}).get("label", engine)
            )
            delivery = "Web" if peer == "web" else "Pendente"
            uid = c.execute(
                "INSERT INTO turns VALUES(NULL,?,?,?,?,?,?,?,?)",
                (k, peer, body, reply, label, delivery, time.time(), t["sku"]),
            ).lastrowid
            return {
                "id": uid,
                "reply": reply,
                "engine": engine,
                "order": t.get("order"),
            }

    def decide(self, c, t, s, ai):
        if s == "quero confirmar meu agendamento" and t["offer"]:
            s = "confirmo"
        authorized = confirm(s)
        counter = (t["terms"] or "").startswith("counter:") and time.time() <= t[
            "expires"
        ]
        if counter and s in (
            "sim",
            "sim, por favor",
            "quero sim",
            "pode sim",
            "pode ser",
            "pode conferir",
            "aceito",
            "ok",
        ):
            # Agreeing to review a counteroffer never commits a booking.
            s = "por " + brl(int(t["terms"][8:]))
            t["terms"] = None
        elif counter:
            t["terms"] = None
        if s in ("sim", "sim, por favor", "quero sim", "pode sim"):
            # A direct affirmative is only consent to a verified booking question.
            last = c.execute(
                "SELECT engine,reply,delivery FROM turns WHERE peer=? ORDER BY id DESC LIMIT 1",
                (t["peer"],),
            ).fetchone()
            authorized = bool(
                t["offer"]
                and last
                and last["engine"].endswith("· conversa")
                and last["reply"].endswith("?")
                and last["delivery"] in ("Aceito pelo WAHA", "Entregue", "Lida", "Web")
            )
            if not authorized:
                if t["offer"]:
                    return "Para reservar esse horário, me diga “pode marcar”."
                if t["choices"]:
                    t["next_slots"] = t["choices"]
                    return "Você prefere " + " ou ".join(map(hour, t["choices"])) + "?"
                return "Que serviço e horário você tem em mente?"
        if (
            not authorized
            and ai.get("intent") == "greet"
            or re.fullmatch(
                r"(?:oi+|ola+|bom dia|boa tarde|boa noite|e ai|opa|oie+)(?:[!, .]+(?:tudo (?:bem|bom|certo)|como vai|como voce esta))?[!?. ]*|tudo (?:bem|bom)[? ]*",
                s,
            )
        ):
            t.update(
                brief=Brief(
                    "greet",
                    "Cumprimente, diga que é a Lia, assistente virtual da Clínica Orla, e pergunte como pode ajudar.",
                ),
                sku=None,
                offer=None,
                day=None,
                start=None,
                terms=None,
            )
            return "Oi! Sou a Lia, assistente virtual da Clínica Orla. Como posso te ajudar?"
        if (
            not authorized
            and ai.get("intent") == "thanks"
            or re.fullmatch(
                r"(?:muito |ta bom,? |ah,? )?(?:obrigad[ao]+|valeu+|brigad[ao]+|agradeco|ate mais|tchau+)(?: mesmo)?[! .]*",
                s,
            )
        ):
            t.update(
                brief=Brief(
                    "thanks",
                    "Agradeça a mensagem com carinho e fique à disposição. Sem perguntas.",
                ),
                offer=None,
                sku=None,
                day=None,
                start=None,
                terms=None,
            )
            return "Imagina! Quando precisar, é só me chamar."
        if re.search(
            r"\b(?:voce e (?:uma? )?(?:robo|humana|ia|pessoa)|quem (?:e voce|fala)|atendente virtual)\b",
            s,
        ):
            t.update(offer=None, terms=None)
            t["brief"] = Brief(
                "greet",
                "Responda com transparência que é a Lia, assistente virtual da Clínica Orla. Pergunte como pode ajudar.",
            )
            return "Sou a Lia, assistente virtual da Clínica Orla. Posso te ajudar com os horários?"
        if s.rstrip("?") == "quais horarios estao disponiveis":
            day = (
                date.fromisoformat(t["day"])
                if t["day"]
                else now().date() + timedelta(days=1)
            )
            options = []
            for item in c.execute("SELECT * FROM services"):
                if t["sku"] and item["sku"] != t["sku"] or floor(item) > item["price"]:
                    continue
                slots = free(c, item, day)
                if slots:
                    options.append(
                        item["name"] + " às " + " ou ".join(map(hour, slots[:2]))
                    )
            if options:
                return (
                    f"Em {day:%d/%m}, temos "
                    + " · ".join(options)
                    + ". Qual você prefere?"
                )
            return "Sem vagas nesse dia. Quer tentar outra data?"
        prior = t["offer"]
        # A partial quote remembers price without authorizing a booking.
        partial = (
            int(t["terms"][6:])
            if (t["terms"] or "").startswith("draft:") and time.time() <= t["expires"]
            else None
        )
        if partial:
            t["terms"] = None
        t["offer"] = None
        if authorized and (not prior or time.time() > t["expires"]):
            return "Não há proposta ativa. Pode repetir o serviço, o dia e a hora?"
        if re.match(r"^(cancel|desist|nao (?:quero|confirmo)|nao$|deixa pra la)", s):
            t.update(sku=None, start=None, day=None)
            return "Deixei a proposta de lado. Para cancelar uma reserva já confirmada, fale com a recepção."
        if not authorized and control(s):
            return "Posso ajudar com os serviços, preços e horários da clínica. O que você gostaria de saber?"
        if not authorized and re.search(
            r"\b(?:endereco|onde fica|localizacao|telefone|estacionamento|pix|cartao|parcelamento|contraindicacoes|remarcar|reagendar|falar com (?:alguem|uma pessoa))\b",
            s,
        ):
            return "Preciso que a equipe da clínica confira isso com você. Por aqui, consigo consultar valores e horários."
        if re.search(
            r"\b(meus horarios|minha reserva|meu agendamento|meus agendamentos)\b", s
        ):
            b = c.execute(
                "SELECT * FROM bookings WHERE peer=? AND status='Agendado' ORDER BY day,start LIMIT 1",
                (t["peer"],),
            ).fetchone()
            if b:
                t["brief"] = Brief(
                    "lookup",
                    "Informe os dados do horário que consta na agenda da pessoa. Não ofereça outra reserva nem fale de pagamentos.",
                    b["name"],
                    b["staff"],
                    day=b["day"],
                    slots=(b["start"],),
                )
                return f"{b['name']} em {date.fromisoformat(b['day']):%d/%m} às {hm(b['start'])} com {b['staff']}."
            return "Não encontrei reserva aberta nesta conversa."
        services = {p["sku"]: p for p in c.execute("SELECT * FROM services")}
        if not authorized:
            exact = [
                k
                for k, p in services.items()
                if re.search(r"\b" + re.escape(normalize(p["name"])) + r"\b", s)
            ]
            matches = [
                k
                for k, p in services.items()
                if normalize(p["name"]) in s
                or (k in ALIASES and re.search(r"\b(" + ALIASES[k] + r")\b", s))
            ]
            if len(exact) == 1 and all(
                k == exact[0]
                or re.search(
                    r"\b(" + ALIASES[k] + r")\b", normalize(services[exact[0]]["name"])
                )
                for k in matches
                if k in ALIASES
            ):
                matches = exact
            if (
                not matches
                and not t["sku"]
                and ai.get("sku") not in services
                and re.search(r"\b(?:relaxar|relaxamento|desestressar)\b", s)
            ):
                matches = [
                    k for k, p in services.items() if "massagem" in normalize(p["name"])
                ]
            if len(matches) > 1:
                return "Vamos agendar um serviço de cada vez. Qual primeiro?"
            if matches and t["sku"] != matches[0]:
                if t["sku"]:
                    t.update(start=None, day=None)
                t.update(sku=matches[0], choices=[])
                prior = partial = None
            if (
                ai.get("intent") == "unknown"
                and not matches
                and not re.search(r"\d|primeir|segund|ultim|barato|desconto", s)
            ):
                t["brief"] = Brief(
                    "other",
                    "A informação solicitada não consta no catálogo. Explique isso sem inventar, ofereça as opções da clínica e pergunte se deseja conhecê-las. Não prometa ações futuras.",
                )
                return "Essa informação eu precisaria conferir com a equipe. Quer que eu veja os horários?"
            if (
                not t["sku"]
                and ai.get("sku") in services
                and len(s) > 6
                and not re.search(r"catalogo|servicos|opcoes", s)
            ):
                t["sku"] = ai["sku"]
            if (
                not t["sku"]
                or (
                    ai.get("intent") == "catalog"
                    and not matches
                    and ai.get("sku") not in services
                )
                or s in ("oi", "ola", "bom dia", "boa tarde", "boa noite")
                or re.search(r"\bcatalogo\b|quais (?:os )?servicos|^opcoes$", s)
            ):
                items = [
                    p["name"] + " " + brl(p["price"])
                    for p in services.values()
                    if floor(p) <= p["price"]
                ]
                t.update(sku=None, start=None, day=None)
                if items:
                    names = tuple(
                        x["name"] for x in services.values() if floor(x) <= x["price"]
                    )
                    t["brief"] = Brief(
                        "choose",
                        "Conte o que oferecemos sem preços e pergunte qual serviço a pessoa procura.",
                        catalog=names,
                    )
                    try:
                        d, m, _ = parse(s)
                        if d:
                            t.update(day=d.isoformat(), start=m)
                    except ValueError:
                        pass
                return (
                    "Olá! Sou a assistente da Clínica Orla (demo). Temos "
                    + " · ".join(items)
                    + ". Qual você prefere?"
                    if items
                    else "Sem serviços disponíveis agora."
                )
        p = services[t["sku"]]
        limit = floor(p)
        terms = repr((p["staff"], p["duration"], p["name"]))
        if limit > p["price"]:
            return "Esse serviço está indisponível. Quer ver outras opções?"
        day_changed = False
        if authorized:
            price = prior
            if t["terms"] != terms or price > p["price"]:
                return "O serviço mudou. Peça uma nova proposta."
        else:
            try:
                choice = select_slot(s, t["choices"])
                if (
                    choice is None
                    and t["choices"]
                    and not re.search(r"\d|amanha|hoje|nao|antes|depois", s)
                    and ai.get("choice") in ("first", "last")
                ):
                    choice = t["choices"][0 if ai["choice"] == "first" else -1]
                if choice is not None:
                    day, m, price = None, choice, None
                else:
                    day, m, price = parse(s)
                if (
                    m is None
                    and price
                    and price <= 2300
                    and t["choices"]
                    and re.fullmatch(
                        r"(?:pode ser |quero |prefiro )?(?:as )?\d{1,2}", s
                    )
                ):
                    m, price = price // 100 * 60, None
            except ValueError:
                return "Pode usar um único horário e valor? Exemplo: amanhã às 14h por R$ 150."
            if day:
                day_changed = t["day"] != day.isoformat()
                t["day"] = day.isoformat()
                if m is None:
                    t["start"] = None
            if m is not None:
                t["start"] = m
            elif (
                ai.get("period") in ("morning", "afternoon", "evening")
                or re.search(
                    r"outro horario|mais cedo|mais tarde|outra opcao|de manha|de tarde",
                    s,
                )
            ) and not price:
                t["start"] = None
            if (
                not m
                and not day
                and not price
                and prior
                and re.search(r"^(sim|ok|confirmo\?|certo|vamos|pode ser)$", s)
            ):
                t["offer"] = prior
                return "Para confirmar essa proposta, escreva CONFIRMO."
            if not price and (
                re.search(
                    "desconto|barato|melhor preco|negociar|abaixa|melhorar esse preco|melhorar o valor",
                    s,
                )
                or (ai.get("intent") == "discount" and not day and m is None and prior)
            ):
                base = prior if prior and t["expires"] >= time.time() else p["price"]
                price = max(limit, base * 95 // 100)
            if (
                not price
                and prior
                and t["expires"] >= time.time()
                and (day or m is not None or ai.get("intent") in ("quote", "schedule"))
            ):
                price = prior
            if (
                partial
                and not price
                and (day or m is not None or ai.get("intent") == "schedule")
            ):
                price = partial
            price = min(price or p["price"], p["price"])
        if price < limit:
            t.update(terms=f"counter:{limit}", expires=time.time() + 600)
            if not authorized:
                t["brief"] = Brief(
                    "discount",
                    "Diga com delicadeza que o valor pedido não é possível. Ofereça o valor disponível e pergunte se a pessoa aceita. Não confirme nada.",
                    p["name"],
                    price=limit,
                )
            return (
                ("O valor mudou. " if authorized else "")
                + f"Não consigo fechar por {brl(price)}. Consigo fazer por {brl(limit)}. Quer que eu confira o horário nesse valor?"
            )
        if not authorized:
            t.update(terms=f"draft:{price}", expires=time.time() + 600)
        if (
            not authorized
            and not t["day"]
            and t["start"] is None
            and (
                ai.get("intent") == "schedule"
                or re.search(
                    r"horarios?|vagas?|disponi|agendar|marcar|\b(?:manha|tarde|noite)\b",
                    s,
                )
            )
        ):
            for offset in (0, 1, 2):
                candidate = now().date() + timedelta(days=offset)
                if suggest(free(c, p, candidate), s):
                    t["day"] = candidate.isoformat()
                    break
        if not t["day"]:
            t["brief"] = Brief(
                "quote",
                "Conte o preço e a duração. Pergunte para qual dia quer marcar.",
                p["name"],
                price=price,
                duration=p["duration"],
            )
            return f"A {p['name'].lower()} dura {p['duration']} minutos e fica em {brl(price)}. Qual dia funciona pra você?"
        day = date.fromisoformat(t["day"])
        slots = free(c, p, day)
        if not slots:
            return "Não tenho horário livre nesse dia. Quer tentar outra data nos próximos 90 dias?"
        if t["start"] not in slots:
            occupied = t["start"] is not None
            after = (
                max(t["choices"], default=0)
                if re.search(r"mais tarde|depois dess|outro horario", s)
                and not day_changed
                else 0
            )
            preference = {
                "morning": " manha",
                "afternoon": " tarde",
                "evening": " noite",
            }.get(ai.get("period"), "")
            options = suggest(slots, s + preference, after)
            t["start"] = None
            if not options:
                return "Não tenho uma vaga nesse período. Pode ser em outro horário ou dia?"
            t.update(next_slots=options, expires=time.time() + 600)
            lead = "Esse horário não está livre. " if occupied else ""
            ask = "Avise que o horário pedido está ocupado. " if occupied else ""
            if re.search("sugere|recomenda|indica|relaxar", s):
                ask += (
                    "Recomende esse serviço com naturalidade e sem alegações clínicas. "
                )
            t["brief"] = Brief(
                "slots",
                ask + "Ofereça os horários livres e pergunte qual prefere.",
                p["name"],
                day=t["day"],
                slots=options,
                price=price
                if price != p["price"] or re.search("preco|quanto|valor", s)
                else None,
            )
            return (
                lead
                + f"{p['name']} por {brl(price)}. Para {when(t['day'])}, tenho "
                + " ou ".join(map(hour, options))
                + ". Qual fica melhor?"
            )
        if not authorized:
            t.update(offer=price, expires=time.time() + 600, terms=terms)
            t["brief"] = Brief(
                "propose",
                "Ofereça o horário e o valor numa frase natural. Termine perguntando se pode marcar ou agendar para a pessoa. Não fale de prazos.",
                p["name"],
                p["staff"],
                price,
                t["day"],
                (t["start"],),
            )
            return f"{p['name']} com {p['staff']} {when(t['day'])} às {hour(t['start'])} por {brl(price)}. Para agendar, responda CONFIRMO em até 10 minutos."
        uid = self.book(c, t["peer"], p, day, t["start"], price)
        reply = f"Prontinho, reserva A{uid} confirmada! {p['name']} com {p['staff']} {when(t['day'])} às {hour(t['start'])}, por {brl(price)}. Pagamento pendente · demonstração."
        t.update(order=uid, day=None, start=None, terms=None, sku=None)
        return reply
