"""Core enumerations for the contract triage domain.

These are *enterprise business rules* in clean-architecture terms: they have no
dependency on any framework, I/O, or outer layer.
"""

from __future__ import annotations

from enum import Enum


class ContractType(str, Enum):
    """The kinds of contract the assistant is trained to triage."""

    MUTUAL_NDA = "mutual_nda"
    ORDER_FORM = "order_form"
    UNKNOWN = "unknown"


class FlagLevel(str, Enum):
    """Traffic-light assessment for a single contract position.

    GREEN  - matches the playbook standard; no human attention needed.
    AMBER  - within an acceptable fallback; a human may glance, low risk.
    RED    - outside acceptable positions; a human MUST review.
    """

    GREEN = "green"
    AMBER = "amber"
    RED = "red"

    @property
    def severity(self) -> int:
        """Higher means more dangerous.

        Ordering is always done explicitly via this property (e.g.
        ``max(levels, key=lambda l: l.severity)``) rather than by defining rich
        comparison operators: this is a ``str`` mix-in enum, so a partially
        defined ``__lt__`` would silently fall back to lexical ``str`` ordering
        for ``__gt__``/``max`` and produce wrong results.
        """
        return {"green": 0, "amber": 1, "red": 2}[self.value]


class RiskRating(str, Enum):
    """Document-level risk, derived from the most severe flag present."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @classmethod
    def from_flag_level(cls, level: FlagLevel) -> "RiskRating":
        return {
            FlagLevel.GREEN: cls.LOW,
            FlagLevel.AMBER: cls.MEDIUM,
            FlagLevel.RED: cls.HIGH,
        }[level]
