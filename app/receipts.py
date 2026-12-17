"""Read-only receipt matching for the authorized test account."""

import time


async def reconcile(wa, sales, recent=False):
    updates = []
    for n in sorted(wa.allow):
        peer = wa.peer(n)
        with sales.db() as c:
            pending = c.execute(
                """SELECT 1 FROM turns WHERE peer=? AND delivery IN ('Incerto','Aceito pelo WAHA','Entregue') AND at>?""",
                (peer, time.time() - 180 if recent else 0),
            ).fetchone()
        if not pending:
            continue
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
                "SELECT * FROM turns WHERE peer=? AND reply<>'' AND delivery NOT IN ('Bloqueado','Pendente') ORDER BY id",
                (peer,),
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
                updates.append((t["id"], result))
    return updates
