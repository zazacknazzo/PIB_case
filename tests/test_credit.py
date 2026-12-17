"""Simulations use disposable local databases and invented economic events."""

import json
import sqlite3
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import credit, credit_data, finance
from app.agenda import now
from app.main import create
from app.sales import Sales

TERMS = {"months": 24, "rate": 200, "stress": 1000, "debt": 50000}


@pytest.fixture
def sales(tmp_path):
    s = Sales(tmp_path / "credit.db", seed=False)
    with s.db(True) as c:
        credit_data.seed(c)
    return s


def run(c, **terms):
    return credit.estimate(c, TERMS | terms)


def test_migration_and_audit(sales):
    Sales(sales.path)
    with sales.db(True) as c:
        credit_data.seed(c)
        assert c.execute("SELECT count(*) FROM credit_close").fetchone()[0] == 6
        assert not c.execute("SELECT 1 FROM ledger").fetchone()
        a = run(c)
        assert a == run(c)
        assert not a["factors"]["measurable"]
        assert c.execute("SELECT count(*) FROM credit_audit").fetchone()[0] == 1
        assert all(r["origin"] == "synthetic-v1" for r in a["history"])
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("UPDATE credit_close SET business='other'")
        assert run(c, rate=0)["digest"] != a["digest"]


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM credit_close",
        "DELETE FROM credit_close WHERE month=(SELECT min(month) FROM credit_close)",
        "UPDATE credit_close SET complete=0 WHERE month=(SELECT max(month) FROM credit_close)",
        "UPDATE credit_close SET interest=NULL",
        "UPDATE credit_close SET receipts=-1",
        "UPDATE credit_close SET month='2099-01-01' WHERE month=(SELECT min(month) FROM credit_close)",
        "UPDATE credit_profile SET minimum=10000",
    ],
)
def test_gaps(sales, change):
    with sales.db(True) as c:
        c.execute(change)
        credit_data.seed(c)
        r = run(c)
        assert r["insufficient"] and r["gaps"] and "quote" not in r


def test_overlap(sales):
    with sales.db(True) as c:
        finance.post(c, "Entrada", "example", "test", 100, credit_data.month(now(), -1))
        assert run(c)["insufficient"]


def test_eligible_cash(sales):
    with sales.db(True) as c:
        before = run(c)
        c.execute(
            "UPDATE credit_close SET fixed=fixed+60000, updated=? WHERE month=(SELECT month FROM credit_close ORDER BY fixed LIMIT 1 OFFSET 2)",
            (now().isoformat(),),
        )
        after = run(c)
        for k in ("cash", "payment", "value"):
            assert after["stress"][k] < before["stress"][k]
        print("Fechamento", before["stress"], after["stress"])
        c.execute("UPDATE credit_close SET receipts=receipts-50000")
        lower = run(c)
        assert lower["stress"]["value"] < after["stress"]["value"]
        c.execute(
            "UPDATE credit_close SET revenue=revenue+50000, borrowing=1000000, advances=50000, refunds=50000, interest=20000"
        )
        assert run(c)["stress"] == lower["stress"]
        assert credit_data.latest_debt(c, now().date()) == 60000
        assert run(c, debt=60000)["stress"]["value"] < lower["stress"]["value"]


def test_schedule_and_minimization(sales):
    with sales.db(True) as c:
        p = c.execute("SELECT * FROM services WHERE sku='PELE'").fetchone()

        def book(days):
            return sales.book(
                c, "private-contact", p, now().date() + timedelta(days=days), 600, 18000
            )

        old = book(0)
        finance.action(c, old, "done")
        finance.action(c, old, "simulate")
        plain = run(c)
        uid = book(1)
        scheduled = run(c)
        first = scheduled["projection"][0]
        assert first["booked"] == 14400
        assert first["ordinary"] < plain["projection"][0]["ordinary"]
        assert scheduled["current"] == plain["current"]
        finance.action(c, uid, "cancel")
        cancelled = run(c)
        assert cancelled["projection"][0]["booked"] == 0
        assert cancelled["current"] == scheduled["current"]
        assert cancelled["factors"]["operations"]["cancellation"] == 5000
        print(
            "Cancelamento",
            scheduled["stress"],
            cancelled["stress"],
            scheduled["factors"]["currentNet"],
            cancelled["factors"]["currentNet"],
        )
        uid = book(2)
        finance.action(c, uid, "simulate")
        advance = run(c)
        assert advance["projection"][0]["booked"] == 0
        assert advance["current"]["Adiantamento"] == 18000
        assert advance["current"]["Receita"] == 18000
        finance.action(c, uid, "refund")
        assert run(c)["factors"]["currentNet"] == plain["factors"]["currentNet"]
        finance.expense(c, "test", "private-title", 50000)
        planned = run(c)
        assert planned["factors"]["currentNet"] == plain["factors"]["currentNet"]
        finance.settle(
            c, c.execute("SELECT id FROM expenses WHERE k='test'").fetchone()[0]
        )
        paid = run(c)
        assert paid["factors"]["currentNet"] == plain["factors"]["currentNet"] - 50000
        assert paid["stress"]["value"] < plain["stress"]["value"]
        for inputs, result in c.execute("SELECT inputs,result FROM credit_audit"):
            for name in (
                "private-contact",
                "private-title",
                "PELE",
                "Clara",
                "peer",
                "chat",
                "cpf",
                "phone",
                "Limpeza",
                "sku",
            ):
                assert name not in inputs + result
            assert json.loads(inputs)["data"]["business"] == "orla-demo"


@pytest.mark.parametrize("n", [1, 6, 12, 13, 36, 120])
def test_horizon_and_coverage(sales, n):
    with sales.db(True) as c:
        r = run(c, months=n, amount=99999999, coverage=17500)
        assert len(r["projection"]) == max(12, n)
        for row in r["projection"][:n]:
            assert row["stress"] <= row["base"] <= row["optimistic"]
            assert (r["quote"]["installment"] + 50000) * 17500 <= row["stress"] * 10000
        assert r["quote"]["amount"] <= r["stress"]["value"]
        assert (
            run(c, months=n, rate=0)["stress"]["value"]
            == run(c, months=n)["stress"]["payment"] * n
        )


def test_single_bad_month_and_reserve(sales):
    with sales.db(True) as c:
        c.execute("UPDATE credit_profile SET reserve=49999,minimum=50000")
        assert run(c)["blocked"] and run(c)["stress"]["value"] == 0
        c.execute("UPDATE credit_profile SET reserve=50000")
        assert run(c)["stress"]["value"] > 0
        finance.expense(c, "commitment", "test", 900000)
        r = run(c)
        assert r["projection"][0]["capacity"] == r["stress"]["value"] == 0
        assert all(m["capacity"] > 0 for m in r["projection"][1:])


def test_api_boundaries(tmp_path):
    with TestClient(
        create(tmp_path / "qa.db", {}), base_url="http://127.0.0.1:8791"
    ) as client:

        def request(**kw):
            return client.post("/api/credit", json=TERMS | kw)

        assert request().json()["insufficient"]
        assert "dívidas" in request(debt=None).json()["gaps"][-1]
        for key, value in [
            ("months", 0),
            ("months", 121),
            ("debt", -1),
            ("amount", 100000000),
            ("rate", -1),
            ("rate", 10001),
            ("stress", 10001),
            ("coverage", 9999),
            ("amount", True),
            ("business", "foreign"),
        ]:
            assert request(**{key: value}).status_code == 422
