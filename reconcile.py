"""Read receipts for the configured test participants only. Never replays a POST."""

import asyncio

from dotenv import dotenv_values

from app.receipts import reconcile
from app.sales import Sales
from app.waha import Waha


async def main():
    wa = Waha(dotenv_values(".env", interpolate=False), None)
    if not await wa.refresh():
        raise SystemExit("Conta não verificada")
    sales = Sales("runtime/opria.sqlite3")
    for uid, status in await reconcile(wa, sales):
        print(uid, status)


if __name__ == "__main__":
    asyncio.run(main())
