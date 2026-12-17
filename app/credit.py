"""Data → Forecast → Risk → Capital. Local, content-addressed audit trail."""

import hashlib
import json

from .agenda import now
from .capital import calculate
from .credit_data import extract
from .forecast import POLICY, forecast
from .risk import scenarios

VERSION = "orla-1.0"


def simulate(data, *, months, rate, debt, stress, amount=None, coverage=15000):
    gaps = list(data["gaps"])
    if debt is None:
        gaps.append("Informe o valor mensal das dívidas atuais.")
    if gaps or len(data["history"]) != 6:
        return {"insufficient": True, "gaps": gaps, "complete": len(data["history"])}
    metrics, projection = forecast(data, months, POLICY)
    rows = scenarios(projection, stress, POLICY)
    results = calculate(rows, months, rate, debt, amount, coverage, data["profile"])
    worst = min(rows[:months], key=lambda r: r["stress"])
    factors = dict(
        metrics,
        bills=data["bills"],
        weakest=worst["month"],
        reserve=data["profile"]["reserve"],
        operations=data["operations"],
    )
    return dict(
        results,
        history=data["history"],
        factors=factors,
        projection=rows,
        policy=POLICY,
        asof=data["asof"],
        current=data["current"],
    )


def estimate(c, terms, *, monthly_delta=0):
    stamp = now()
    data = extract(c, stamp.date())
    if monthly_delta:
        data["monthlyDelta"] = monthly_delta
    inputs = json.dumps(
        {"data": data, "terms": terms, "policy": POLICY}, sort_keys=True
    )
    digest = hashlib.sha256((VERSION + inputs).encode()).hexdigest()
    previous = c.execute(
        "SELECT result FROM credit_audit WHERE digest=?", (digest,)
    ).fetchone()
    if previous:
        return json.loads(previous[0])
    result = dict(
        simulate(data, **terms),
        version=VERSION,
        calculated=stamp.isoformat(),
        digest=digest,
    )
    c.execute(
        "INSERT INTO credit_audit VALUES(?,?,?,?,?)",
        (digest, stamp.isoformat(), VERSION, inputs, json.dumps(result)),
    )
    c.execute(
        "DELETE FROM credit_audit WHERE julianday(calculated) < julianday(?, '-90 days')",
        (stamp.isoformat(),),
    )
    return result
