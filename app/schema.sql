CREATE TABLE IF NOT EXISTS services(sku TEXT PRIMARY KEY,name UNIQUE,staff,duration,price,cost,fee,minimum);
CREATE TABLE IF NOT EXISTS talks(peer TEXT PRIMARY KEY,sku,day,start,offer,expires,paused DEFAULT 0,terms);
CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY,k UNIQUE,peer,body,reply,engine,delivery,at,sku);
CREATE TABLE IF NOT EXISTS bookings(
 id INTEGER PRIMARY KEY,ref UNIQUE,created,peer,sku,name,staff,day,start,duration,price,cost,fee,minimum,listed,gain,
 status,payment,charge UNIQUE,checkout);
CREATE INDEX IF NOT EXISTS by_day ON bookings(day,staff);
CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY,k UNIQUE,title,amount,paid DEFAULT 0,booking UNIQUE);
CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,at,kind,source,title,amount,UNIQUE(source,kind));
CREATE TABLE IF NOT EXISTS demo(version PRIMARY KEY);
CREATE TABLE IF NOT EXISTS suggestions(peer TEXT PRIMARY KEY,slots TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS handoffs(peer TEXT PRIMARY KEY REFERENCES talks(peer));
CREATE INDEX IF NOT EXISTS by_peer ON turns(peer,id);

-- One reconciled close per business/month. NULL is unknown, never a paid zero.
CREATE TABLE IF NOT EXISTS credit_close(
 business TEXT NOT NULL CHECK(business='orla-demo'),
 month TEXT NOT NULL, origin TEXT NOT NULL CHECK(origin='synthetic-v1'),
 updated TEXT NOT NULL, complete INTEGER NOT NULL CHECK(complete IN (0,1)),
 receipts INTEGER, advances INTEGER, refunds INTEGER, revenue INTEGER,
 variable INTEGER, fixed INTEGER, taxes INTEGER, working INTEGER, withdrawals INTEGER,
 borrowing INTEGER, amortization INTEGER, interest INTEGER,
 PRIMARY KEY(business,month)
);
CREATE TABLE IF NOT EXISTS credit_profile(
 business TEXT PRIMARY KEY CHECK(business='orla-demo'),
 reserve INTEGER, minimum INTEGER
);
CREATE TABLE IF NOT EXISTS credit_audit(
 digest TEXT PRIMARY KEY, calculated TEXT NOT NULL,
 version TEXT NOT NULL, inputs TEXT NOT NULL, result TEXT NOT NULL
);
