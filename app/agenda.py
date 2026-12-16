"""Hours and local availability. All customer-facing times are in São Paulo."""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/Sao_Paulo")


def now():
    return datetime.now(ZONE)


def hm(minute):
    return f"{minute // 60:02}:{minute % 60:02}"


def free(c, service, day):
    today = now()
    if not today.date() <= day <= today.date() + timedelta(days=90):
        return []
    busy = list(
        c.execute(
            """SELECT start,duration FROM bookings WHERE day=? AND staff=?
        AND status!='Cancelado'""",
            (day.isoformat(), service["staff"]),
        )
    )

    def available(m):
        if day == today.date() and m <= today.hour * 60 + today.minute:
            return False
        return all(m + service["duration"] <= a or m >= a + b for a, b in busy)

    return [m for m in range(540, 1081 - service["duration"], 30) if available(m)]


def parse(s):
    today = now().date()
    day = minute = amount = None

    def date_part(m):
        nonlocal day
        if day:
            raise ValueError()
        token = m[0]
        if "/" in token:
            d, mo, *yr = map(int, token.split("/"))
            day = today.replace(year=yr[0] if yr else today.year, month=mo, day=d)
            if not yr and day < today:
                day = day.replace(year=day.year + 1)
        elif token in ("hoje", "amanha", "depois de amanha"):
            day = today + timedelta(
                days=["hoje", "amanha", "depois de amanha"].index(token)
            )
        else:
            idx = [
                "segunda",
                "terca",
                "quarta",
                "quinta",
                "sexta",
                "sabado",
                "domingo",
            ].index(token.split("-")[0])
            day = today + timedelta(days=(idx - today.weekday()) % 7 or 7)
        return " "

    s = re.sub(
        r"\b(?:depois de amanha|amanha|hoje|\d{1,2}/\d{1,2}(?:/\d{4})?|(?:segunda|terca|quarta|quinta|sexta)(?:-feira)?|sabado|domingo)\b",
        date_part,
        s,
    )

    def hour_part(m):
        nonlocal minute
        if minute is not None:
            raise ValueError()
        h = int(m[1] or m[3])
        mm = int(m[2] or 0)
        if h < 7 and re.search("tarde|noite", s):
            h += 12
        if h > 23 or mm >= 60:
            raise ValueError()
        minute = h * 60 + mm
        return " "

    s = re.sub(
        r"\b(?:(\d{1,2})\s*(?:h(?:oras?)?|:)\s*(\d{2})?|(?:as|pelas)\s+(\d{1,2})(?!\s*[:h]))\b",
        hour_part,
        s,
    )
    if re.search(r"\d\s*:|:\s*\d", s):
        raise ValueError()
    nums = re.findall(r"\d+(?:[.,]\d+)?", s)
    if nums:
        if (
            len(nums) != 1
            or re.search(r"[-%/]|parcelas?|desconto de|a menos|\bmil\b", s)
            or not re.fullmatch(r"\d{1,5}(?:[.,]\d{1,2})?", nums[0])
        ):
            raise ValueError()
        whole, _, dec = nums[0].replace(",", ".").partition(".")
        amount = int(whole) * 100 + int(dec.ljust(2, "0"))
        if not amount:
            raise ValueError()
    return day, minute, amount
