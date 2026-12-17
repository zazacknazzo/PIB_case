"""Deterministic cash forecast in cents, all rates in basis points."""

from calendar import monthrange
from datetime import date
from math import isqrt
from statistics import median_low

from .credit_data import month, ratio

POLICY = {
    "haircut": 2000,
    "costPressure": 300,
    "cancellations": 1000,
    "upside": 500,
    "trendCap": 300,
    "trendWeight": 1000,
}


def robust(values):
    # Winsorize one observation per tail, then shrink toward the median.
    ordered = sorted(values)
    return (
        sum(ordered[1:-1]) + ordered[1] + ordered[-2] + 6 * median_low(values)
    ) // 12


def forecast(data, months, policy):
    history, ops = data["history"], data["operations"]
    today = date.fromisoformat(data["asof"])
    incomes = [h["income"] for h in history]
    normal = robust(incomes)
    recent = sum(incomes[-3:]) // 3
    # Convex blend with a capped downside only. Do not compound short trends.
    baseline = max(
        normal - abs(normal) * policy["trendCap"] // 10000,
        normal + min(0, recent - normal) * policy["trendWeight"] // 10000,
    )
    variable = robust([h["variable"] for h in history])
    fixed = robust([h["fixed"] for h in history])
    needs = sum(
        robust([h[k] for h in history]) for k in ("taxes", "working", "withdrawals")
    )
    average = sum(incomes) // 6
    flows = data["current"]
    realized = (
        flows.get("Entrada", 0) + flows.get("Adiantamento", 0) - flows.get("Estorno", 0)
    )
    # Replace only elapsed exposure in a six-month reference. Never annualize a partial month.
    days = monthrange(today.year, today.month)[1]

    def adjust(reference, actual):
        return reference + (actual * days - reference * today.day) // (6 * days)

    income = adjust(baseline, realized)
    costs = adjust(fixed, flows["fixedPaid"]) + adjust(variable, flows["variablePaid"])
    measurable = ops["realization"] is not None and ops["collection"] is not None
    weight = (
        ops["realization"] * ops["collection"] * (10000 - policy["haircut"]) // 10**8
        if measurable
        else 0
    )
    metrics = {
        "normal": normal,
        "trend": baseline - normal,
        "volatility": ratio(
            isqrt(sum((x - average) ** 2 for x in incomes) // 6), abs(average)
        ),
        "weight": weight,
        "measurable": measurable,
        "fixed": fixed,
        "variable": variable,
        "needs": needs,
        "currentNet": realized - flows.get("Saída", 0),
    }
    projection = []
    for index in range(1, max(months, 12) + 1):
        period = month(today, index)
        booking = ops["schedule"].get(period, {})
        # First instalment also bears outstanding commitments from this month.
        carry = ops["schedule"].get(month(today), {}) if index == 1 else {}

        scheduled = {
            key: booking.get(key, 0) + carry.get(key, 0)
            for key in ("share", "unpaid", "cost")
        }
        share = min(10000, scheduled["share"])
        booked = scheduled["unpaid"] * weight // 10000
        # Replace expected turnover and its associated cost, never add gross to baseline.
        displaced = max(0, income) * share // 10000
        replaced = adjust(variable, flows["variablePaid"]) * share // 10000
        projection.append(
            {
                "month": period,
                "ordinary": income - displaced,
                "booked": booked,
                "operating": costs
                - replaced
                + scheduled["cost"]
                + data.get("monthlyDelta", 0),
                "needs": needs,
                "bills": data["bills"] if index == 1 else 0,
            }
        )
    return metrics, projection
