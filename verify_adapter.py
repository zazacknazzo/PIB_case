"""Optional, explicitly requested contract checks on exclusive test accounts."""

import argparse
import asyncio

from dotenv import dotenv_values
from fastapi import HTTPException

from app.external import External
from app.sales import Sales


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("adapter", choices=["omie", "google"])
    parser.add_argument("id", type=int)
    args = parser.parse_args()
    ext = External(
        Sales("runtime/opria.sqlite3"), dotenv_values(".env", interpolate=False), None
    )
    try:
        if args.adapter == "omie":
            await ext.service(args.id)
            print("Serviço de teste consultado.")
        else:
            await ext.project(args.id)
            print("Cópia estática verificada no calendário de teste.")
    except HTTPException as exc:
        raise SystemExit(exc.detail) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    asyncio.run(main())
