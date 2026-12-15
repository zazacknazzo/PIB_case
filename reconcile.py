"""Read receipts for the configured test participants only. Never replays a POST."""

import asyncio
import hashlib

from dotenv import dotenv_values

from app.sales import Sales
from app.waha import Waha


async def main():
    wa = Waha(dotenv_values(".env", interpolate=False), None)
    if not await wa.refresh():
        raise SystemExit("Conta não verificada")
    sales = Sales("runtime/pib.sqlite3")
    for n in wa.allow:
        peer = "wa-" + hashlib.sha256((wa.secret + n).encode()).hexdigest()[:10]
        chat = (
            await wa.api(
                "GET",
                "contacts/check-exists",
                params={"phone": n, "session": "default"},
            )
        ).json()
        if not chat.get("numberExists"):
            continue
        msgs = (
            await wa.api(
                "GET",
                "default/chats/" + chat["chatId"] + "/messages",
                params={"limit": 40, "downloadMedia": "false"},
            )
        ).json()
        with sales.db(True) as c:
            rows = c.execute(
                "SELECT * FROM turns WHERE peer=? ORDER BY id", (peer,)
            ).fetchall()
            for t in rows:
                matches = [
                    m
                    for m in msgs
                    if m.get("fromMe") is True
                    and m.get("body") == t["reply"]
                    and -2 <= m["timestamp"] - t["at"] < 45
                    and m.get("ackName") in ("READ", "DEVICE")
                ]
                if (
                    len(matches) != 1
                    or sum(
                        1
                        for x in rows
                        if x["reply"] == t["reply"]
                        and abs(x["at"] - matches[0]["timestamp"]) < 45
                    )
                    != 1
                ):
                    continue
                result = "Lida" if matches[0]["ackName"] == "READ" else "Entregue"
                if t["delivery"] in ("Lida", result):
                    continue
                c.execute("UPDATE turns SET delivery=? WHERE id=?", (result, t["id"]))
                sales.log(
                    c,
                    "ack",
                    "WhatsApp · " + result,
                    f"Resposta {t['id']} verificada no WAHA",
                    t["sku"],
                    peer,
                )
                print(t["id"], result)


if __name__ == "__main__":
    asyncio.run(main())
