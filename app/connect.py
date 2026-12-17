"""Future boundary only. No transport, partner, application or decision."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CapacitySummary:
    version: str
    audit_digest: str
    months: int
    sustainable_payment: int
    theoretical_limit: int


class Connect(Protocol):
    def validate_simulation(self, summary: CapacitySummary) -> None: ...
