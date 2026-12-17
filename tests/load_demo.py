"""Run only against an isolated instance you control. Reuse sessions across stages."""

import asyncio
import statistics
import sys
import time

import httpx


async def main(url):
    visitors = [
        httpx.AsyncClient(base_url=url, headers={"origin": url}, timeout=45)
        for _ in range(100)
    ]
    for n in (10, 30, 50, 100):
        durations = []
        errors = []

        async def visitor(i, n=n, durations=durations, errors=errors):
            client = visitors[i]

            async def request(method, path, **kwargs):
                start = time.perf_counter()
                try:
                    r = await client.request(method, path, **kwargs)
                    r.raise_for_status()
                    return r
                finally:
                    durations.append((time.perf_counter() - start) * 1000)

            try:
                await request("GET", "/")
                state = (await request("GET", "/api/state")).json()
                turn = (
                    await request(
                        "POST",
                        "/api/chat",
                        json={"key": str(n), "text": "Limpeza de pele amanhã às 14h"},
                    )
                ).json()
                assert "CONFIRMO" in turn["reply"]
                await request(
                    "POST",
                    "/api/expenses",
                    json={"key": str(n), "title": "Oficina", "amount": n + i},
                )
                new = (await request("GET", "/api/state")).json()
                assert new["money"]["bills"] - state["money"]["bills"] == n + i
                result = (
                    await request(
                        "POST",
                        "/api/credit",
                        json={"months": 12, "rate": 180, "stress": 1000, "debt": 50000},
                    )
                ).json()
                assert result["stress"]["value"] >= 0
            except (httpx.HTTPError, AssertionError, KeyError, ValueError) as exc:
                errors.append(repr(exc)[:120])

        start = time.perf_counter()
        await asyncio.gather(*(visitor(i) for i in range(n)))
        print(
            n,
            len(durations),
            len(errors),
            round(statistics.median(durations)),
            round(statistics.quantiles(durations, n=100)[94]),
            round(max(durations)),
            round(time.perf_counter() - start, 2),
            errors[:2],
            flush=True,
        )
    await asyncio.gather(*(c.aclose() for c in visitors))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
