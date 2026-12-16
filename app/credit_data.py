"""SQLite boundary for the single, fictional Orla business."""

from calendar import monthrange
from random import Random

from .agenda import now

BUSINESS = "orla-demo"
FIELDS = [
    "receipts",
    "advances",
    "refunds",
    "revenue",
    "variable",
    "fixed",
    "taxes",
    "working",
    "withdrawals",
    "borrowing",
    "amortization",
    "interest",
]


def month(day, offset=0):
    year, m = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return f"{year:04}-{m + 1:02}-01"


def seed(c):
    # A missing close on subsequent launches must remain missing.
    stamp = now()
    if c.execute("SELECT 1 FROM credit_profile").fetchone():
        return
    if c.execute("SELECT 1 FROM credit_close").fetchone():
        return
    catalog = c.execute("SELECT price,cost,fee FROM services ORDER BY sku").fetchall()
    if not catalog:
        return
    c.execute("INSERT INTO credit_profile VALUES(?,NULL,NULL)", (BUSINESS,))
    rng = Random(17)
    for offset in range(-6, 0):
        period = month(stamp, offset)
        if c.execute(
            "SELECT 1 FROM ledger WHERE substr(at,1,7)=?", (period[:7],)
        ).fetchone():
            continue
        sales = [rng.choice(catalog) for _ in range(rng.randint(118, 132))]
        revenue = sum(p for p, _, _ in sales)
        costs = sum(cost + (p * fee + 9999) // 10000 for p, cost, fee in sales)
        c.execute(
            """INSERT INTO credit_close VALUES(?,?,?,?,1,?,0,0,?,?,?,?,?,?,0,?,?)""",
            (
                BUSINESS,
                period,
                "synthetic-v1",
                stamp.isoformat(),
                revenue,
                revenue,
                costs,
                rng.randint(250000, 290000),
                revenue * 6 // 100,
                30000,
                110000,
                40000,
                10000,
            ),
        )


def ratio(n, d):
    return n * 10000 // d if d else None


def operations(c, today):
    # Only numeric groups cross the boundary. No customer-level recurrence.
    done, cancelled, collected, revenue, gain = c.execute("""
        SELECT sum(status='Realizado'),sum(status='Cancelado'),
        sum(status='Realizado' AND payment IN ('Simulado','Recebido')),
        sum(CASE WHEN status='Realizado' THEN price ELSE 0 END),
        sum(CASE WHEN status='Realizado' THEN gain ELSE 0 END)
        FROM bookings WHERE status IN ('Realizado','Cancelado')""").fetchone()
    done, cancelled = done or 0, cancelled or 0
    top = c.execute("""SELECT max(total) FROM
        (SELECT sum(price) total FROM bookings WHERE status='Realizado' GROUP BY sku)""").fetchone()[
        0
    ]
    staff = c.execute("SELECT count(DISTINCT staff) FROM services").fetchone()[0]
    occupied = c.execute(
        """SELECT sum(duration) FROM bookings
        WHERE status!='Cancelado' AND substr(day,1,7)=?""",
        (today.isoformat()[:7],),
    ).fetchone()[0]
    schedule = {}
    for m, gross, unpaid, cost, minutes in c.execute(
        """
        SELECT substr(day,1,7),sum(price),
        sum(CASE WHEN payment='Pendente' THEN price ELSE 0 END),sum(price-gain),sum(duration)
        FROM bookings WHERE day>=? AND status='Agendado' AND payment!='Estornado'
        GROUP BY substr(day,1,7)""",
        (today.isoformat(),),
    ):
        capacity = staff * 540 * monthrange(int(m[:4]), int(m[5:]))[1]
        schedule[m + "-01"] = {
            "gross": gross,
            "unpaid": unpaid,
            "cost": cost,
            "share": ratio(minutes, capacity) or 0,
        }
    return {
        "done": done,
        "cancelled": cancelled,
        "realization": ratio(done, done + cancelled),
        "cancellation": ratio(cancelled, done + cancelled),
        "collection": ratio(collected or 0, done),
        "margin": ratio(gain, revenue),
        "concentration": ratio(top, revenue),
        "occupancy": ratio(
            occupied or 0, staff * 540 * monthrange(today.year, today.month)[1]
        ),
        "recurrence": None,
        "schedule": schedule,
    }


def extract(c, today):
    profile = c.execute(
        "SELECT reserve,minimum FROM credit_profile WHERE business=?", (BUSINESS,)
    ).fetchone()
    periods = [month(today, i) for i in range(-6, 0)]
    history, gaps = [], []
    for period in periods:
        row = c.execute(
            "SELECT * FROM credit_close WHERE business=? AND month=?",
            (BUSINESS, period),
        ).fetchone()
        if not row or not row["complete"]:
            gaps.append(f"Fechamento pendente em {period[5:7]}/{period[:4]}.")
            continue
        if c.execute(
            "SELECT 1 FROM ledger WHERE substr(at,1,7)=?", (period[:7],)
        ).fetchone():
            gaps.append("Há lançamentos sobrepostos ao histórico importado.")
            continue
        if any(type(row[k]) is not int or not 0 <= row[k] <= 10**11 for k in FIELDS):
            gaps.append("Confira os valores de caixa e dívida no fechamento.")
            continue
        income = row["receipts"] + row["advances"] - row["refunds"]
        out = sum(
            row[k] for k in ("variable", "fixed", "taxes", "working", "withdrawals")
        )
        history.append(dict(row, income=income, out=out))
    if (
        not profile
        or any(v is not None and (type(v) != int or v < 0) for v in profile)
        or (profile[0] is None) != (profile[1] is None)
    ):
        gaps.append("Confira o cadastro da reserva de caixa.")
    if c.execute(
        "SELECT 1 FROM credit_close WHERE month>=?", (month(today),)
    ).fetchone():
        gaps.append(
            "Confira o período dos fechamentos. O mês atual ainda está em andamento."
        )
    flows = dict(
        c.execute(
            """SELECT kind,sum(amount) FROM ledger
        WHERE substr(at,1,7)=? AND kind IN ('Entrada','Adiantamento','Estorno','Saída','Receita','Custo','Despesa')
        GROUP BY kind""",
            (today.isoformat()[:7],),
        )
    )
    paid_cost = c.execute(
        """SELECT coalesce(sum(l.amount),0) FROM ledger l
        JOIN expenses e ON l.source='D'||e.id WHERE l.kind='Saída'
        AND e.booking IS NOT NULL AND substr(l.at,1,7)=?""",
        (today.isoformat()[:7],),
    ).fetchone()[0]
    flows["variablePaid"] = paid_cost
    flows["fixedPaid"] = flows.get("Saída", 0) - paid_cost
    bills = c.execute(
        "SELECT coalesce(sum(amount),0) FROM expenses WHERE paid=0"
    ).fetchone()[0]
    return {
        "business": BUSINESS,
        "asof": today.isoformat(),
        "history": history,
        "gaps": gaps,
        "profile": dict(profile) if profile else {},
        "current": flows,
        "bills": bills,
        "operations": operations(c, today),
    }


def latest_debt(c, today):
    row = c.execute(
        """SELECT amortization+interest FROM credit_close
        WHERE business=? AND month=? AND complete=1""",
        (BUSINESS, month(today, -1)),
    ).fetchone()
    return row[0] if row and type(row[0]) is int and 0 <= row[0] <= 99999999 else None
