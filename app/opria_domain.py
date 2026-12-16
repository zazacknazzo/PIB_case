"""Ópria demo: centavos inteiros, agenda e registros financeiros transacionais."""
import hashlib
import math
import re
import sqlite3
import time
import unicodedata
import uuid
from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Sao_Paulo")
SERVICES = [
    ("PELE", "Limpeza de pele", "Ana", 60, 18000, 4500, 2500, 2500),
    ("MASSAGEM", "Massagem", "Julia", 60, 15000, 2500, 3000, 2500),
    ("FACIAL", "Tratamento facial", "Ana", 90, 35000, 9500, 2500, 2500),
    ("LASER", "Depilação a laser", "Marina", 30, 25000, 6000, 2500, 2500),
]
# fee includes proportional commission/payment fees in this fictional clinic.
def now():
    return datetime.now(TZ)

def money(n):
    return ("R$ " + f"{n / 100:,.2f}").replace(",", "_").replace(".", ",").replace("_", ".")

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))

def cents(s):
    return int((Decimal(str(s).replace(",", ".")) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

def floor(s):
    den = 10000 - s["fee"] - s["minimum"]
    return (s["cost"] * 10000 + den - 1) // den

def contribution(s, price):
    fee = (price * s["fee"] + 5000) // 10000
    return price - s["cost"] - fee

def month_start(d, offset=0):
    y, m = divmod(d.year * 12 + d.month - 1 + offset, 12)
    return date(y, m + 1, 1)

class Opria:
    def __init__(self, path, seed=True):
        self.path = path
        with self.db(True) as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY,name TEXT,professional TEXT,duration INTEGER,price INTEGER,cost INTEGER,fee INTEGER,minimum INTEGER);
            CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,ref TEXT UNIQUE,peer TEXT,service TEXT,professional TEXT,start TEXT,end TEXT,price INTEGER,cost INTEGER,fee INTEGER,status TEXT,paid INTEGER DEFAULT 0,payment TEXT DEFAULT 'Pendente',paid_at TEXT,realized_at TEXT,charge TEXT);
            CREATE TABLE IF NOT EXISTS proposals(peer TEXT PRIMARY KEY,service TEXT,start TEXT,price INTEGER,expires REAL,paused INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,key TEXT UNIQUE,peer TEXT,body TEXT,reply TEXT,delivery TEXT DEFAULT 'Local');
            CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY,description TEXT,amount INTEGER,due TEXT,paid_at TEXT);
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
            """)
            cols={r["name"] for r in c.execute("PRAGMA table_info(expenses)")}
            if "kind" not in cols:
                c.execute("ALTER TABLE expenses ADD COLUMN kind TEXT NOT NULL DEFAULT 'operating'")
            if "booking_id" not in cols:
                c.execute("ALTER TABLE expenses ADD COLUMN booking_id INTEGER")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS expenses_booking_unique ON expenses(booking_id) WHERE booking_id IS NOT NULL")
            c.executemany("INSERT OR IGNORE INTO services VALUES(?,?,?,?,?,?,?,?)", SERVICES)
            if seed and not c.execute("SELECT 1 FROM meta WHERE key='seed'").fetchone():
                self.seed(c)
                c.execute("INSERT INTO meta VALUES('seed','1')")
            # Idempotent migration of historical or already completed demo bookings.
            for b in c.execute("SELECT * FROM bookings WHERE status='Realizado'").fetchall():
                self.service_cost(c,b,b["realized_at"] or b["start"][:10],b["realized_at"] if b["ref"].startswith("H-") else None)

    def service_cost(self,c,b,due,paid=None):
        amount=b["price"]-contribution(b,b["price"])
        if amount:
            c.execute("INSERT OR IGNORE INTO expenses(description,amount,due,paid_at,kind,booking_id) VALUES(?,?,?,?,?,?)",
            ("Insumos, comissões e taxas do atendimento #"+str(b["id"]),amount,due,paid,"variable",b["id"]))

    @contextmanager
    def db(self, write=False):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            if write:
                c.execute("BEGIN IMMEDIATE")
            with c:
                yield c
        finally:
            c.close()

    def seed(self, c):
        today = now().date()
        # Explicit synthetic history; individual completed/paid services, no imported customers.
        for offset in (-3, -2, -1, 0):
            m = month_start(today, offset)
            days = min(monthrange(m.year, m.month)[1], today.day - 1 if offset == 0 else 22)
            for day in range(1, days + 1):
                d = m.replace(day=day)
                if d.weekday() == 6:
                    continue
                for j, sid in enumerate(("PELE", "MASSAGEM", "LASER")):
                    s = c.execute("SELECT * FROM services WHERE id=?", (sid,)).fetchone()
                    st = datetime.combine(d, datetime.strptime(f"{10+j}:00", "%H:%M").time(), TZ)
                    end = st + timedelta(minutes=s["duration"])
                    c.execute("""INSERT INTO bookings(ref,peer,service,professional,start,end,price,cost,fee,status,paid,payment,paid_at,realized_at)
                    VALUES(?,?,?,?,?,?,?,?,?,'Realizado',1,'Simulado',?,?)""",
                    ("H-" + st.strftime("%Y%m%d%H%M") + sid, "Histórico fictício", sid, s["professional"], st.isoformat(),end.isoformat(),s["price"],s["cost"],s["fee"],d.isoformat(),d.isoformat()))
            for label, amount, day in [("Aluguel",120000,5),("Energia e internet",35000,10),("Despesas administrativas",25000,15)]:
                due = m.replace(day=day).isoformat()
                if offset == 0 and day > today.day:
                    paid = None
                else:
                    paid = due
                c.execute("INSERT INTO expenses(description,amount,due,paid_at) VALUES(?,?,?,?)",(label,amount,due,paid))
        tomorrow = today + timedelta(days=1)
        s = c.execute("SELECT * FROM services WHERE id='PELE'").fetchone()
        st = datetime.combine(tomorrow, datetime.strptime("10:00","%H:%M").time(), TZ)
        c.execute("""INSERT INTO bookings(ref,peer,service,professional,start,end,price,cost,fee,status)
        VALUES(?,?,?,?,?,?,?,?,?,'Agendado')""",("DEMO-AGENDA","Cliente demonstração",s["id"],s["professional"],st.isoformat(),(st+timedelta(minutes=60)).isoformat(),s["price"],s["cost"],s["fee"]))

    def available(self,c,s,st):
        if st < now() or st.hour < 9 or st.minute not in (0,30):
            return False
        end = st + timedelta(minutes=s["duration"])
        if end.date()!=st.date() or end.hour>18 or (end.hour==18 and end.minute):
            return False
        return not c.execute("""SELECT 1 FROM bookings WHERE professional=? AND status!='Cancelado' AND start<? AND end>?""",
        (s["professional"],end.isoformat(),st.isoformat())).fetchone()

    def slots(self,c,s,d):
        result=[]
        for h in range(9,18):
            for minute in (0,30):
                st=datetime(d.year,d.month,d.day,h,minute,tzinfo=TZ)
                if self.available(c,s,st):
                    result.append(st.strftime("%H:%M"))
        return result

    def edit(self,sid,changes):
        if not changes or set(changes)-{"price","cost","fee","minimum"} or any(type(v) is not int or v<0 or v>100000000 for v in changes.values()):
            raise ValueError("Valores inválidos.")
        with self.db(True) as c:
            s=c.execute("SELECT * FROM services WHERE id=?",(sid,)).fetchone()
            if not s: raise ValueError("Serviço não encontrado.")
            s=dict(s)|changes
            if not s["price"] or s["fee"]+s["minimum"]>=10000:
                raise ValueError("Preço e percentuais inválidos.")
            c.execute("UPDATE services SET price=?,cost=?,fee=?,minimum=? WHERE id=?",(s["price"],s["cost"],s["fee"],s["minimum"],sid))
            return floor(s)

    def say(self,peer,key,body,hint=None):
        k=hashlib.sha256((peer+"|"+key).encode()).hexdigest()
        with self.db(True) as c:
            if c.execute("SELECT 1 FROM messages WHERE key=?",(k,)).fetchone():
                return {"duplicate":True}
            result=self.decide(c,peer,body,hint)
            uid=c.execute("INSERT INTO messages(key,peer,body,reply) VALUES(?,?,?,?)",(k,peer,body,result["reply"])).lastrowid
            return dict(result,id=uid)

    def decide(self,c,peer,body,hint=None):
        text=norm(body).strip().rstrip("!?.")
        p=c.execute("SELECT * FROM proposals WHERE peer=?",(peer,)).fetchone()
        def reply(s,**kw): return {"reply":s,**kw}
        if text in ("sair","parar","stop"):
            c.execute("INSERT OR REPLACE INTO proposals(peer,paused) VALUES(?,1)",(peer,))
            return reply("Atendimento pausado. Envie VOLTAR para retomar.")
        if text=="voltar":
            c.execute("DELETE FROM proposals WHERE peer=?",(peer,))
            return reply("Voltei! Qual serviço você procura?")
        if p and p["paused"]:
            return reply("Atendimento pausado. Envie VOLTAR para retomar.")
        if text in ("cancelar","desistir"):
            c.execute("DELETE FROM proposals WHERE peer=?",(peer,))
            return reply("Proposta cancelada. Agendamentos já confirmados não foram alterados.")
        if text in ("confirmo","confirmo o agendamento","confirmo o pedido"):
            if not p or not p["start"] or p["price"] is None or p["expires"]<time.time():
                return reply("Não há uma proposta válida. Informe serviço, horário e valor.")
            s=c.execute("SELECT * FROM services WHERE id=?",(p["service"],)).fetchone()
            st=datetime.fromisoformat(p["start"])
            if p["price"]<floor(s) or p["price"]>s["price"] or not self.available(c,s,st):
                c.execute("UPDATE proposals SET price=NULL,expires=0 WHERE peer=?",(peer,))
                if not self.available(c,s,st):
                    return reply("Esse horário ficou indisponível. Escolha outro.")
                return reply("As condições mudaram. O menor valor permitido agora é "+money(floor(s))+". Faça uma nova proposta.")
            end=st+timedelta(minutes=s["duration"])
            bid=c.execute("""INSERT INTO bookings(ref,peer,service,professional,start,end,price,cost,fee,status)
            VALUES(?,?,?,?,?,?,?,?,?,'Agendado')""",(uuid.uuid4().hex,peer,s["id"],s["professional"],st.isoformat(),end.isoformat(),p["price"],s["cost"],s["fee"])).lastrowid
            c.execute("DELETE FROM proposals WHERE peer=?",(peer,))
            return reply(f"Agendamento confirmado! {s['name']} dia {st:%d/%m} às {st:%H:%M}, com {s['professional']}. Valor: {money(p['price'])}. Pagamento pendente.",booking=bid)
        sid=next((v for aliases,v in [(("limpeza","pele"),"PELE"),(("massagem",),"MASSAGEM"),(("facial","tratamento"),"FACIAL"),(("laser","depilacao"),"LASER")] if any(a in text for a in aliases)),None)
        if not sid and hint in {s[0] for s in SERVICES}: sid=hint
        if not sid and p and p["service"]: sid=p["service"]
        if not sid or text in ("catalogo","servicos","oi","ola"):
            items=c.execute("SELECT * FROM services ORDER BY rowid").fetchall()
            return reply("Olá! Serviços: "+"; ".join(s["name"]+" "+money(s["price"]) for s in items)+". Qual deseja? Você pode dizer: limpeza de pele amanhã às 14h por 150.")
        s=c.execute("SELECT * FROM services WHERE id=?",(sid,)).fetchone()
        if floor(s)>s["price"]:
            c.execute("DELETE FROM proposals WHERE peer=?",(peer,))
            return reply("Esse serviço precisa de um orçamento atualizado. Consulte o estabelecimento.")
        d=now().date()+timedelta(days=1)
        st=None
        if p and p["service"]==sid and p["start"] and p["expires"]>=time.time():
            st=datetime.fromisoformat(p["start"]); d=st.date()
        if "hoje" in text: d=now().date(); st=None
        if "amanha" in text: d=now().date()+timedelta(days=1); st=None
        dm=re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b",text)
        if dm:
            try:
                d=date(int(dm[3] or now().year),int(dm[2]),int(dm[1])); st=None
            except ValueError: return reply("Data inválida. Informe dia e mês.")
        tm=re.search(r"\b(\d{1,2})(?:h(?:(\d{2}))?|:(\d{2}))\b",text)
        if tm:
            try: st=datetime(d.year,d.month,d.day,int(tm[1]),int(tm[2] or tm[3] or 0),tzinfo=TZ)
            except ValueError: return reply("Horário inválido.")
        price=s["price"]
        if p and p["service"]==sid and p["price"] is not None and p["expires"]>=time.time(): price=p["price"]
        pm=re.search(r"(?:\bpor\s+(?:r\$\s*)?|r\$\s*)(\d{1,6}(?:[,.]\d{1,2})?)\b",text)
        if pm: price=min(s["price"],cents(pm[1]))
        elif "desconto" in text: price=max(floor(s),price*95//100)
        if price<floor(s):
            price=floor(s)
        if not st or not self.available(c,s,st):
            opts=self.slots(c,s,d)
            c.execute("INSERT OR REPLACE INTO proposals VALUES(?,?,?,?,?,0)",(peer,sid,None,price,time.time()+600))
            return reply(f"{s['name']} por {money(price)}. Horários em {d:%d/%m}: "+(", ".join(opts[:10]) if opts else "nenhum disponível")+". Qual horário prefere? Informe a data se não for amanhã.")
        c.execute("INSERT OR REPLACE INTO proposals VALUES(?,?,?,?,?,0)",(peer,sid,st.isoformat(),price,time.time()+600))
        return reply(f"Posso agendar {s['name']} em {st:%d/%m} às {st:%H:%M} com {s['professional']} por {money(price)}. Responda CONFIRMO para reservar.")

    def delivered(self,uid,status,peer):
        with self.db(True) as c:
            c.execute("UPDATE messages SET delivery=? WHERE id=?",(status,uid))
            if status!="Aceito pelo WAHA":
                c.execute("UPDATE proposals SET price=NULL,expires=0 WHERE peer=?",(peer,))

    def action(self,bid,action):
        with self.db(True) as c:
            b=c.execute("SELECT * FROM bookings WHERE id=?",(bid,)).fetchone()
            if not b: raise ValueError("Agendamento não encontrado.")
            if action=="realizar":
                if b["status"]=="Realizado": return
                if b["status"]!="Agendado": raise ValueError("Agendamento cancelado.")
                day=now().date().isoformat()
                c.execute("UPDATE bookings SET status='Realizado',realized_at=? WHERE id=?",(day,bid))
                self.service_cost(c,b,day)
            elif action=="simular_pagamento":
                if b["paid"]: return
                if b["status"]=="Cancelado" or b["charge"] or b["payment"]!="Pendente": raise ValueError("Verifique o pagamento antes da baixa.")
                c.execute("UPDATE bookings SET paid=1,payment='Simulado',paid_at=? WHERE id=?",(now().date().isoformat(),bid))
            elif action=="cancelar":
                if b["paid"] or b["charge"] or b["payment"]!="Pendente" or b["status"]=="Realizado": raise ValueError("Reembolso ou revisão manual necessária.")
                c.execute("UPDATE bookings SET status='Cancelado' WHERE id=?",(bid,))
            else: raise ValueError("Ação inválida.")

    def expense(self,description,amount,due):
        if not isinstance(description,str) or not description.strip() or len(description)>100 or type(amount) is not int or not 0<amount<=100000000 or not isinstance(due,str): raise ValueError("Despesa inválida.")
        due=date.fromisoformat(due).isoformat()
        with self.db(True) as c:
            c.execute("INSERT INTO expenses(description,amount,due) VALUES(?,?,?)",(description.strip(),amount,due))

    def pay_expense(self,eid):
        with self.db(True) as c:
            c.execute("UPDATE expenses SET paid_at=? WHERE id=? AND paid_at IS NULL",(now().date().isoformat(),eid))

    def snapshot(self):
        today=now().date()
        month=month_start(today).isoformat()
        with self.db() as c:
            services=[dict(s)|{"floor":floor(s)} for s in c.execute("SELECT * FROM services ORDER BY rowid")]
            bookings=[dict(b)|{"gain":contribution(b,b["price"])} for b in c.execute("SELECT b.*,s.name FROM bookings b JOIN services s ON b.service=s.id ORDER BY b.start DESC")]
            expenses=[dict(e) for e in c.execute("SELECT * FROM expenses ORDER BY due DESC,id DESC")]
            messages=[dict(m) for m in c.execute("SELECT id,peer,body,reply,delivery FROM messages ORDER BY id DESC LIMIT 60")][::-1]
            proposals=[dict(p) for p in c.execute("SELECT * FROM proposals WHERE price IS NOT NULL AND expires>?",(time.time(),))]
        completed=[b for b in bookings if b["status"]=="Realizado" and b["realized_at"] and b["realized_at"]>=month]
        receipts=sum(b["price"] for b in bookings if b["paid_at"] and b["paid_at"]>=month)
        expenses_paid=sum(e["amount"] for e in expenses if e["paid_at"] and e["paid_at"]>=month)
        incurred=sum(e["amount"] for e in expenses if e["kind"]!="variable" and e["due"]<=today.isoformat() and e["due"]>=month)
        revenue=sum(b["price"] for b in completed)
        gain=sum(b["gain"] for b in completed)
        # All outflows reflect explicit expense settlements, including service costs.
        history=[]
        for i in (-3,-2,-1):
            start=month_start(today,i).isoformat(); end=month_start(today,i+1).isoformat()
            bs=[b for b in bookings if b["paid_at"] and start<=b["paid_at"]<end and b["status"]=="Realizado"]
            rev=sum(b["price"] for b in bs); var=sum(b["price"]-b["gain"] for b in bs)
            exp=sum(e["amount"] for e in expenses if e["kind"]!="variable" and e["due"]>=start and e["due"]<end)
            history.append({"month":start[:7],"revenue":rev,"variable":var,"expenses":exp,"surplus":rev-var-exp})
        future=[b for b in bookings if b["status"]=="Agendado" and today.isoformat()<=b["start"][:10]<=(today+timedelta(days=30)).isoformat()]
        return {"services":services,"bookings":[b for b in bookings if b["start"][:10]>=month],"expenses":[e for e in expenses if e["due"]>=month or not e["paid_at"]],"messages":messages,"proposals":proposals,"today":today.isoformat(),"tomorrow":(today+timedelta(days=1)).isoformat(),"finance":{"revenue":revenue,"variable":revenue-gain,"gain":gain,"expenses":incurred,"result":gain-incurred,"received":receipts,"paid_expenses":expenses_paid,"movement":receipts-expenses_paid,"receivable":sum(b["price"] for b in bookings if b["status"]!="Cancelado" and not b["paid"]),"payable":sum(e["amount"] for e in expenses if not e["paid_at"]),"future":sum(b["price"] for b in future),"future_gain":sum(b["gain"] for b in future),"history":history,"by_service":[{"name":s["name"],"gain":sum(b["gain"] for b in completed if b["service"]==s["id"]),"count":sum(b["service"]==s["id"] for b in completed)} for s in services]}}
