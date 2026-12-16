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
