from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.legacy.sales import Sales


@pytest.fixture
def s(tmp_path):
    return Sales(tmp_path / "test.db")


def test_fractional_cent_and_tiny_difference(s):
    assert s.edit("AURA", cost=30001) == 40002
    assert "não consigo" in s.turn("web", "a", "Fone 400,01")["reply"]
    assert "CONFIRMO" in s.turn("web", "b", "400,02")["reply"]


def test_revalidate_stock(s):
    s.turn("web", "a", "2 fones por 450 cada")
    s.edit("AURA", stock=1)
    s.turn("web", "b", "confirmo")
    assert not s.state()["orders"]


def test_one_sale_under_contention(s):
    s.edit("AURA", stock=1)
    for peer in ["a", "b"]:
        s.turn(peer, "1", "Fone por 450")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda peer: s.turn(peer, "2", "confirmo"), ["a", "b", "a", "b"]))
    assert len(s.state()["orders"]) == 1 and s.state()["products"][0]["stock"] == 0


def test_confirm_must_be_explicit_and_current(s):
    s.turn("web", "a", "Fone 450")
    s.turn("web", "b", "não confirmo")
    s.turn("wa", "a", "confirmo")
    s.turn("web", "c", "confirmo?", {"sku": "AURA", "intent": "quote", "order": True})
    assert not s.state()["orders"]


def test_restart_dedup_and_pause(s):
    s.turn("wa", "1", "Fone 450")
    s.turn("wa", "2", "sair")
    s = Sales(s.path)
    assert s.turn("wa", "3", "CONFIRMO").get("ignored")
    s.turn("wa", "4", "voltar")
    assert s.turn("wa", "1", "Fone 450")["duplicate"]
    s.turn("wa", "5", "CONFIRMO")
    assert not s.state()["orders"]


def test_no_forced_sku_switch_or_negotiation_after_cancel(s):
    s.turn("web", "1", "Fone por 450")
    assert (
        "Fone Aura"
        in s.turn(
            "web", "2", "Dá pra fazer por 435?", {"sku": "PULSE", "intent": "discount"}
        )["reply"]
    )
    s.turn("web", "3", "cancela por favor")
    s.turn("web", "4", "confirmo")
    assert not s.state()["orders"]


def test_discount_and_change_quantity(s):
    s.turn("web", "a", "2 fones")
    assert "450,00" in s.turn("web", "b", "Faz 450?")["reply"]
    assert (
        "427,50"
        in s.turn(
            "web", "c", "abaixa mais um pouco?", {"sku": "NONE", "intent": "discount"}
        )["reply"]
    )
    s.turn("web", "d", "confirmo")
    o = s.state()["orders"][0]
    assert (o["qty"], o["total"]) == (2, 85500)


def test_bad_catalog_change(s):
    with pytest.raises(ValueError):
        s.edit("AURA", minimum=9500)
    with pytest.raises(ValueError):
        s.edit("AURA", cost=-1)
    with pytest.raises(ValueError):
        s.edit("AURA", price=499.99)
    assert s.state()["products"][0]["floor"] == 40000
