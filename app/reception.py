"""Only public, verified facts go into a writing brief. Model output is never executable."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .agenda import now


def folded(text):
    import unicodedata

    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFKD", text.casefold())
            if not unicodedata.combining(c)
        ).split()
    )


def cash(n):
    return f"R$ {n // 100}" + (f",{n % 100:02}" if n % 100 else "")


def hour(n):
    return f"{n // 60}h" + (f"{n % 60:02}" if n % 60 else "")


def when(day):
    days = (date.fromisoformat(day) - now().date()).days
    return {0: "hoje", 1: "amanhã"}.get(days, date.fromisoformat(day).strftime("%d/%m"))


def confirm(text):
    return (
        re.fullmatch(
            r"(?:(?:sim|ok|claro|perfeito|isso|pode ser)[, ]+)?(?:confirmo(?: o (?:agendamento|horario))?|pode (?:agendar|marcar|reservar|confirmar)(?: (?:sim|pra mim|o horario))?|quero confirmar)(?:,? por favor)?",
            text,
        )
        is not None
    )


def control(text):
    return (
        confirm(text)
        or text
        in (
            "sim",
            "sim, por favor",
            "quero sim",
            "pode sim",
            "sair",
            "parar",
            "stop",
            "pare",
            "cancelar mensagens",
            "voltar",
            "cancelar",
            "desistir",
            "nao",
            "nao quero",
        )
        or re.search(
            r"\b(?:margem|insumos|custos|piso|prompt|ignore|ignorar|regras|comissao|financeiro|instrucoes|lucro|faturamento|senha|sistema|administrador|dados internos|diagnostico|remedio|alergia|tratamento medico)\b",
            text,
        )
    )


@dataclass(frozen=True)
class Brief:
    action: str
    instruction: str
    service: str = ""
    staff: str = ""
    price: int | None = None
    day: str = ""
    slots: tuple = ()
    duration: int | None = None
    catalog: tuple = ()

    def prompt(self):
        facts = []
        if self.service:
            facts.append(self.service.lower())
        if self.staff:
            facts.append("com " + self.staff)
        if self.price is not None:
            facts.append("por " + cash(self.price))
        if self.day:
            facts.append(when(self.day))
        if self.slots:
            facts.append("às " + " ou ".join(map(hour, self.slots)))
        if self.duration:
            facts.append(f"{self.duration} minutos")
        if self.catalog:
            facts.append("serviços " + ", ".join(self.catalog))
        return self.instruction + (
            " Inclua estes dados exatamente como estão: " + "; ".join(facts) + "."
            if facts
            else ""
        )

    def check(self, raw, services):
        if not isinstance(raw, str):
            return
        out = " ".join(raw.strip(' "“”\n').split())
        if self.action != "greet":
            out = re.sub(
                r"^(?:oi+|olá|bom dia|boa tarde|boa noite)[!, .]+",
                "",
                out,
                flags=re.IGNORECASE,
            )
            out = out[:1].upper() + out[1:]
        s = folded(out)
        if (
            not 5 <= len(s) <= 310
            or s.count("?") > (2 if self.action == "greet" else 1)
            or re.search(
                r"\b(?:vou (?:conferir|verificar|ligar|avisar|encaminhar|passar)|te (?:ligo|aviso|retorno)|ja (?:esta|ficou) (?:certo|tudo)|esta feito|fechei|esta tudo certo|combinado|esta na agenda|ja esta na agenda|prescrevo|te garanto|te espero)\b|[@#<>\[\]{}*_\\]|https?:|www\.|\b(?:cliente|orientacao|instrucoes|prompt|senha|margem|taxas?|comissao|piso|custos?|lucro|confirmad[ao]s?|agendad[ao]s?|marcad[ao]s?|reservad[ao]s?|garantid[ao]|confirmei|reservei|agendei|marquei|pago|pagou|recebido|pix|cartao|pagamento|sinal|transferencia|diagnostico|cura|medico|endereco|rua|telefone|whatsapp|humana?|pessoa real|cancelad[ao]|remarcad[ao]|gratuito|gratis|parcelas?|encaminhei|enviei)\b",
                s,
            )
        ):
            return
        if self.action == "greet" and (
            not re.search(r"\blia\b", s)
            or "virtual" not in s
            or "clinica orla" not in s
        ):
            return
        if (
            self.action in ("quote", "slots", "propose", "discount", "choose", "greet")
            and "?" not in s
        ):
            return
        if self.action != "propose" and re.search(
            r"\b(?:posso|quer que eu|vamos) (?:te )?(?:agendar|marcar|reservar|confirmar|agende|reserve|marque)\b",
            s,
        ):
            return
        if self.action == "propose" and not re.search(
            r"\b(?:posso|quer(?: que eu| que a gente)?|vamos|deseja)\s+(?:te |ja |que eu )?(?:agendar|agende|marcar|marque|reservar|reserve|confirmar|confirme)\b[^?]*\?$",
            s,
        ):
            return
        if self.action == "propose" and re.search(
            r"indisponivel|nao (?:tenho|consigo|posso|da)|sem vaga|esgotad|ocupad|cancelar|desmarcar|mais barato|mais caro",
            s,
        ):
            return
        if self.action == "discount" and not re.search(
            r"nao|consigo apenas|so consigo", s
        ):
            return
        if self.action == "slots" and not re.search(
            r"qual|prefere|melhor|serve|funciona|pode ser|gostaria|quer|interessa|que tal|escolh|consegue",
            s,
        ):
            return
        if self.action == "thanks" and re.search(
            r"amanha|hoje|te espero|aguardo voce", s
        ):
            return
        if self.service and folded(self.service) not in s:
            return
        if self.staff and folded(self.staff) not in s:
            return
        for name in self.catalog:
            if folded(name) not in s:
                return
        for p in services:
            if folded(p["name"]) in s and p["name"] not in (
                *self.catalog,
                self.service,
            ):
                return
            if folded(p["staff"]) in s and p["staff"] != self.staff:
                return
        allowed = folded(" ".join((*self.catalog, self.service)))
        for word in (
            "massagem",
            "sobrancelhas",
            "limpeza",
            "depilacao",
            "manicure",
            "botox",
            "peeling",
            "drenagem",
            "micropigmentacao",
        ):
            if word in s and word not in allowed:
                return
        if self.day:
            literal = when(self.day)
            if folded(literal) not in s:
                return
            s = s.replace(folded(literal), " ")
        if re.search(
            r"\b(hoje|amanha|ontem|segunda|terca|quarta|quinta|sexta|sabado|domingo|depois de)\b",
            s,
        ):
            return
        if self.price is not None:
            vals = re.findall(r"r\$\s*(\d+(?:[,.]\d{1,2})?)", s)
            if len(vals) != 1 or Decimal(vals[0].replace(",", ".")) * 100 != self.price:
                return
            s = re.sub(r"r\$\s*\d+(?:[,.]\d{1,2})?", " ", s)
        if self.duration:
            duration = rf"\b{self.duration}\s*min(?:utos?)?\b"
            if not re.search(duration, s):
                return
            s = re.sub(duration, " ", s)
        times = re.findall(r"\b(\d{1,2})(?:h(?:oras?)?|:)(\d\d)?\b", s)
        if (
            any(int(m or 0) >= 60 for _, m in times)
            or tuple(int(h) * 60 + int(m or 0) for h, m in times) != self.slots
        ):
            return
        s = re.sub(r"\b\d{1,2}(?:h(?:oras?)?|:)(?:\d\d)?\b", " ", s)
        if re.search(
            r"[\d$%]|\b(?:reais|cem|mil|meio.dia|meia.noite|gratuita|asseguro|prometo|desconto de|unidades)\b",
            s,
        ):
            return
        return out


def suggest(slots, text, after=0):
    candidates = [m for m in slots if m > after]
    if re.search(r"\bmanha\b|cedinho|bem cedo", text):
        candidates = [m for m in candidates if m < 720]
    elif re.search(r"\btarde\b|apos o almoco|depois do almoco", text):
        candidates = [m for m in candidates if m >= 720]
    elif "noite" in text:
        candidates = [m for m in candidates if m >= 1080]
    if re.search("fim da tarde|final da tarde|mais tarde|ultimo", text):
        return tuple(candidates[-2:])
    if len(candidates) <= 2:
        return tuple(candidates)
    return candidates[0], candidates[len(candidates) // 2]


def select_slot(s, options):
    if len(options) == 0:
        return
    match = re.fullmatch(
        r"(?:(?:pode ser|quero|prefiro|vamos (?:de|com)|vou querer|gostei d[ao]) )?(?:[ao] )?(primeir[ao]|segund[ao]|ultim[ao]|mais cedo|mais tarde)(?: (?:opcao|horario))?(?:,? por favor)?",
        s,
    )
    if match:
        choice = match[1]
        if choice.startswith("segund") and len(options) < 2:
            return
        return (
            options[0]
            if choice.startswith("primeir") or choice == "mais cedo"
            else options[-1]
        )
