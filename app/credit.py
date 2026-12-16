"""Isolated fictional cash history. No bookings or consumer records are inputs."""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from .agenda import now


def history():
    month = now().date().replace(day=1)
    rows = []
    for income, out in [
        (1640000, 1150000),
        (1580000, 1130000),
        (1490000, 1070000),
        (1560000, 1100000),
        (1420000, 1040000),
        (1510000, 1090000),
    ]:
        month = (month - timedelta(days=1)).replace(day=1)
        rows.append(
            {"month": month.isoformat(), "income": income, "out": out, "complete": True}
        )
    return rows


def simulate(rows, months=24, rate=200, debt=50000, stress=1000, amount=None):
    required = history()
    if len(rows) != len(required) or any(
        r.get("month") != m["month"]
        or r.get("complete") is not True
        or any(type(r.get(k)) != int or r[k] < 0 for k in ("income", "out"))
        for r, m in zip(rows, required)
    ):
        return {"insufficient": True}

    i = Decimal(rate) / 10000
    factor = (1 - (1 + i) ** (-months)) / i if i else Decimal(months)

    def scenario(drop):
        cash = sum(r["income"] * (10000 - drop) - r["out"] * 10000 for r in rows) // (
            len(rows) * 10000
        )
        payment = max(0, cash * 2 // 3 - debt)
        value = int(payment * factor)
        return {"cash": cash, "payment": payment, "value": value}

    stressed = scenario(stress)
    principal = stressed["value"] if amount is None else min(amount, stressed["value"])
    exact = Decimal(principal) / factor
    installment = int(exact.to_integral_value(rounding=ROUND_HALF_UP))
    # Round once for the whole term, including when the rate is zero.
    total = int((exact * months).to_integral_value(rounding=ROUND_HALF_UP))
    return {
        "base": scenario(0),
        "stress": stressed,
        "quote": {
            "amount": principal,
            "installment": installment,
            "total": total,
            "interest": total - principal,
            "remaining": stressed["cash"] - debt - installment,
        },
        "history": rows,
        "coverage": "1,5",
    }
