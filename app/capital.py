from decimal import ROUND_HALF_UP, Decimal


def calculate(rows, months, rate, debt, amount, coverage, profile):
    interest = Decimal(rate) / 10000
    factor = (1 - (1 + interest) ** (-months)) / interest if rate else Decimal(months)
    blocked = profile["reserve"] is not None and profile["reserve"] < profile["minimum"]

    def capacity(cash):
        return 0 if blocked else max(0, cash * 10000 // coverage - debt)

    def scenario(key):
        cash = min(r[key] for r in rows[:months])
        payment = capacity(cash)
        return {"cash": cash, "payment": payment, "value": int(payment * factor)}

    result = {key: scenario(key) for key in ("base", "stress", "optimistic")}
    for row in rows:
        row["capacity"] = capacity(row["stress"])
    limit = result["stress"]["value"]
    principal = limit if amount is None else min(amount, limit)
    exact = Decimal(principal) / factor
    payment = int(exact.to_integral_value(rounding=ROUND_HALF_UP))
    total = int((exact * months).to_integral_value(rounding=ROUND_HALF_UP))
    return dict(
        result,
        blocked=blocked,
        coverage=str(Decimal(coverage) / 10000).replace(".", ","),
        quote={
            "amount": principal,
            "installment": payment,
            "total": total,
            "interest": total - principal,
            "remaining": result["stress"]["cash"] - debt - payment,
        },
    )
