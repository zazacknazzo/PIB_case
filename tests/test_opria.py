from fastapi.testclient import TestClient
from app.opria import create
from app.opria_domain import Opria, now

def test_service_flow_and_finance(tmp_path):
    s=Opria(tmp_path/"demo.db",seed=False)
    say=lambda i,t:s.say("web",str(i),t)
    assert "CONFIRMO" in say(1,"Limpeza de pele amanhã às 14h por 150")["reply"]
    s.edit("PELE",{"cost":9000})
    assert "mudaram" in say(2,"CONFIRMO")["reply"]
    assert not s.snapshot()["bookings"]
    assert "CONFIRMO" in say(3,"Limpeza de pele amanhã às 14h por 180")["reply"]
    b=say(4,"CONFIRMO")["booking"]
    assert say(4,"CONFIRMO")=={"duplicate":True}
    assert s.snapshot()["finance"]["revenue"]==0
    assert s.snapshot()["finance"]["receivable"]==18000
    assert "CONFIRMO" not in s.say("other","1","Limpeza de pele amanhã às 14h por 180")["reply"]
    s.action(b,"simular_pagamento")
    assert s.snapshot()["finance"]["received"]==18000
    assert s.snapshot()["finance"]["revenue"]==0
    s.action(b,"realizar")
    f=s.snapshot()["finance"]
    assert f["revenue"]==18000 and f["gain"]==4500
    assert f["payable"]==13500
    e=next(e for e in s.snapshot()["expenses"] if e["booking_id"]==b)
    s.pay_expense(e["id"])
    assert s.snapshot()["finance"]["movement"]==4500
    s.expense("Material",1000,now().date().isoformat())
    assert s.snapshot()["finance"]["result"]==3500
    s.action(b,"realizar")
    assert s.snapshot()["finance"]["revenue"]==18000

def test_http(tmp_path):
    with TestClient(create(tmp_path/"api.db",env={},seed=False),base_url="http://127.0.0.1:8791") as c:
        assert c.get("/").status_code==200
        assert c.get("/opria.js").status_code==200
        assert c.get("/api/state").json()["finance"]["revenue"]==0
        assert c.post("/api/chat",json={"key":"1","text":"Massagem amanhã às 15h"}).status_code==200
        b=c.post("/api/chat",json={"key":"2","text":"CONFIRMO"}).json()["booking"]
        assert c.post(f"/api/bookings/{b}/simular_pagamento",json={}).status_code==200
        assert c.post(f"/api/bookings/{b}/realizar",json={}).status_code==200
        assert c.get("/api/state").json()["finance"]["revenue"]==15000
        assert c.post("/api/waha",json={}).status_code==403
        assert c.get("/api/state",headers={"host":"example.com"}).status_code==403

def test_seed_history(tmp_path):
    s=Opria(tmp_path/"seed.db")
    data=s.snapshot()
    assert len(data["finance"]["history"])==3
    assert all(x["revenue"]>0 for x in data["finance"]["history"])
    assert len(data["services"])==4
    before=data["finance"]
    assert Opria(tmp_path/"seed.db").snapshot()["finance"]==before


def test_seeded_variable_expenses_not_double_counted(tmp_path):
    s=Opria(tmp_path/"seed.db")
    f=s.snapshot()["finance"]
    assert f["movement"]==f["received"]-f["paid_expenses"]
    assert f["result"]==f["revenue"]-f["variable"]-f["expenses"]

def test_optional_ai_classification(tmp_path):
    import httpx
    def fake(r):
        assert r.url.host=="api.openai.com"
        return httpx.Response(200,json={"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":'{"service":"LASER"}'}]}]})
    with TestClient(create(tmp_path/"ai.db",env={"PIB_OPENAI_KEY":"test"},transport=httpx.MockTransport(fake),seed=False),base_url="http://127.0.0.1:8791") as c:
        out=c.post("/api/chat",json={"key":"1","text":"Quero remoção de pelos amanhã às 14h"}).json()
        assert "CONFIRMO" in out["reply"] and "Depilação" in out["reply"]
        assert c.get("/api/state").json()["bookings"]==[]

def test_asaas_mock(tmp_path):
    import httpx, json
    state={}
    def fake(r):
        assert r.url.host=="api-sandbox.asaas.com"
        if r.method=="POST":
            p=json.loads(r.content)
            state.update({"id":"pay_test","customer":p["customer"],"value":p["value"],"externalReference":p["externalReference"],"status":"PENDING"})
        else:
            state["status"]="RECEIVED"
        return httpx.Response(200,json=state)
    env={"PIB_ASAAS_KEY":"test","PIB_ASAAS_CUSTOMER":"cus_test"}
    with TestClient(create(tmp_path/"asaas.db",env=env,transport=httpx.MockTransport(fake),seed=False),base_url="http://127.0.0.1:8791") as c:
        c.post("/api/chat",json={"key":"1","text":"Massagem amanhã às 15h"})
        b=c.post("/api/chat",json={"key":"2","text":"CONFIRMO"}).json()["booking"]
        assert c.post(f"/api/asaas/{b}",json={}).status_code==200
        assert c.get("/api/state").json()["finance"]["received"]==0
        assert c.post(f"/api/asaas/{b}",json={}).status_code==200
        assert c.get("/api/state").json()["finance"]["received"]==15000
