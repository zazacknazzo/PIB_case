from tests.legacy.sales import Sales


def test_reprice_then_confirm(tmp_path):
    sales = Sales(tmp_path / "test.db")

    def say(i, s):
        return sales.turn("web", str(i), s)["reply"]

    assert "CONFIRMO" in say(1, "Consegue o fone por 450?")
    assert sales.state()["orders"] == []
    sales.edit("AURA", cost=36000)
    assert sales.state()["products"][0]["floor"] == 48000
    assert "480,00" in say(2, "CONFIRMO")
    assert "480,00" in say(3, "E por 450?")
    assert sales.state()["orders"] == []
    assert "CONFIRMO" in say(4, "Fechamos por 480?")
    say(5, "CONFIRMO")
    assert sales.turn("web", "5", "CONFIRMO") == {"duplicate": True}
    say(6, "CONFIRMO")
    state = sales.state()
    assert len(state["orders"]) == 1
    assert state["orders"][0]["gain"] == 9600
    assert state["products"][0]["stock"] == 23
