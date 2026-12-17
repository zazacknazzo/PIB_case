from .agenda import now


def post(c, kind, source, title, amount, at=None):
    c.execute(
        "INSERT INTO ledger VALUES(NULL,?,?,?,?,?)",
        (at or now().isoformat(), kind, source, title, amount),
    )


def booking(c, uid):
    b = c.execute("SELECT * FROM bookings WHERE id=?", (uid,)).fetchone()
    if not b:
        raise ValueError("Agendamento inexistente.")
    return b


def expense(c, key, title, amount, uid=None, at=None):
    if not title.strip() or not 0 < amount <= 99999999:
        raise ValueError("Informe a descrição e o valor da conta.")
    cur = c.execute(
        "INSERT OR IGNORE INTO expenses(k,title,amount,booking) VALUES(?,?,?,?)",
        (key, title.strip(), amount, uid),
    )
    if cur.rowcount:
        post(c, "Custo" if uid else "Despesa", f"D{cur.lastrowid}", title, amount, at)
    return cur.lastrowid


def settle(c, uid, at=None):
    e = c.execute("SELECT * FROM expenses WHERE id=?", (uid,)).fetchone()
    if not e:
        raise ValueError("Conta inexistente.")
    if not e["paid"]:
        c.execute("UPDATE expenses SET paid=1 WHERE id=?", (uid,))
        post(c, "Saída", f"D{uid}", e["title"], e["amount"], at)


def action(c, uid, op, at=None):
    b = booking(c, uid)
    source = f"A{uid}"
    status, pay = b["status"], b["payment"]

    def record(kind):
        post(c, kind, source, b["name"], b["price"], at)

    if op == "cancel" and status == "Cancelado":
        return
    if status == "Cancelado":
        raise ValueError("Atendimento cancelado.")
    if pay == "Estornado" and op == "done":
        raise ValueError("Cancele o horário estornado e agende novamente.")
    if op == "done":
        if status == "Realizado":
            return
        c.execute("UPDATE bookings SET status='Realizado' WHERE id=?", (uid,))
        record("Receita")
        variable = b["price"] - b["gain"]
        if variable:
            expense(
                c,
                "cost:" + source,
                f"Insumos e comissões · {source}",
                variable,
                uid,
                at,
            )
    elif op in ("simulate", "received"):
        if pay in ("Simulado", "Recebido"):
            return
        if op == "simulate" and (pay != "Pendente" or b["charge"]):
            raise ValueError("Confira a cobrança existente.")
        if op == "received" and not b["charge"]:
            raise ValueError("Cobrança ausente.")
        c.execute(
            "UPDATE bookings SET payment=? WHERE id=?",
            ("Simulado" if op == "simulate" else "Recebido", uid),
        )
        record("Adiantamento" if status == "Agendado" else "Entrada")
    elif op == "refund":
        if pay == "Estornado":
            return
        if status != "Agendado" or pay != "Simulado":
            raise ValueError("Estorno disponível para adiantamento simulado.")
        c.execute("UPDATE bookings SET payment='Estornado' WHERE id=?", (uid,))
        record("Estorno")
    elif op == "cancel":
        if status != "Agendado" or pay not in ("Pendente", "Estornado") or b["charge"]:
            raise ValueError(
                "Só é possível cancelar antes da realização, sem cobrança ou adiantamento em aberto."
            )
        c.execute("UPDATE bookings SET status='Cancelado' WHERE id=?", (uid,))
        record("Cancelamento")
    else:
        raise ValueError("Ação inválida.")


def report(c):
    events = [
        dict(x) for x in c.execute("SELECT * FROM ledger ORDER BY at DESC,id DESC")
    ]
    period = now().strftime("%Y-%m")

    def total(*kinds):
        return sum(
            e["amount"] for e in events if e["at"][:7] == period and e["kind"] in kinds
        )

    def sum_query(q):
        return c.execute("SELECT coalesce(sum(" + q).fetchone()[0]

    income = total("Entrada", "Adiantamento")
    out = total("Saída", "Estorno")
    revenue = total("Receita")
    costs = total("Custo")
    overhead = total("Despesa")
    return {
        "period": period,
        "ledger": events,
        "expenses": [
            dict(r)
            for r in c.execute(
                "SELECT id,title,amount,paid,booking FROM expenses ORDER BY id DESC"
            )
        ],
        "money": {
            "income": income,
            "out": out,
            "net": income - out,
            "revenue": revenue,
            "costs": costs,
            "overhead": overhead,
            "result": revenue - costs - overhead,
            "due": sum_query(
                "price),0) FROM bookings WHERE status!='Cancelado' AND payment NOT IN ('Simulado','Recebido')"
            ),
            "contracted": sum_query("price),0) FROM bookings WHERE status='Agendado'"),
            "advances": sum_query(
                "price),0) FROM bookings WHERE status='Agendado' AND payment IN ('Simulado','Recebido')"
            ),
            "bills": sum_query("amount),0) FROM expenses WHERE paid=0"),
        },
        "contributions": [
            dict(r)
            for r in c.execute(
                """SELECT name,count(*) count,sum(price) revenue,sum(gain) gain FROM bookings b
        JOIN ledger l ON l.source='A'||b.id AND l.kind='Receita' WHERE substr(l.at,1,7)=? GROUP BY name""",
                (period,),
            )
        ],
    }
