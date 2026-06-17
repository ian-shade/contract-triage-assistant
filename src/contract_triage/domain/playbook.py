"""The playbook: the team's standard positions, expressed as data.

This is the heart of the system's value. It encodes "what is fine vs what a
human must see" so that the 80% boilerplate is handled automatically and only
genuine deviations are surfaced.

Rules are *pure data* (loaded from YAML) and evaluated by pure functions, so the
whole decision engine is deterministic and trivially unit-testable - no LLM, no
I/O. New positions are added by editing config, not code.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from .enums import ContractType, FlagLevel
from .models import ExtractedTerms, Flag


class PlaybookRule(BaseModel):
    """One standard position and how to grade a contract against it.

    Supported ``kind`` values:
        numeric      - lower is better; graded by green_max / amber_max.
        band         - acceptable inside a green range; amber range; else red.
        categorical  - graded by membership in green / amber sets.
        boolean      - graded against an expected boolean.
    """

    field: str
    kind: str
    description: str
    missing: FlagLevel = FlagLevel.AMBER  # policy when the value is absent

    # numeric
    green_max: Optional[float] = None
    amber_max: Optional[float] = None
    # band
    green_range: Optional[tuple[float, float]] = None
    amber_range: Optional[tuple[float, float]] = None
    # categorical
    green: Optional[list[str]] = None
    amber: Optional[list[str]] = None
    # boolean
    expected: Optional[bool] = None
    on_mismatch: FlagLevel = FlagLevel.RED

    def evaluate(self, value: object) -> FlagLevel:
        """Grade a single extracted value. Pure; no side effects."""
        if value is None:
            return self.missing

        dispatch = {
            "numeric": self._eval_numeric,
            "band": self._eval_band,
            "categorical": self._eval_categorical,
            "boolean": self._eval_boolean,
        }
        try:
            return dispatch[self.kind](value)
        except KeyError as exc:  # pragma: no cover - guards config typos
            raise ValueError(f"Unknown rule kind: {self.kind!r}") from exc

    def _eval_numeric(self, value: object) -> FlagLevel:
        v = float(value)  # type: ignore[arg-type]
        if self.green_max is not None and v <= self.green_max:
            return FlagLevel.GREEN
        if self.amber_max is not None and v <= self.amber_max:
            return FlagLevel.AMBER
        return FlagLevel.RED

    def _eval_band(self, value: object) -> FlagLevel:
        v = float(value)  # type: ignore[arg-type]
        if self.green_range and self.green_range[0] <= v <= self.green_range[1]:
            return FlagLevel.GREEN
        if self.amber_range and self.amber_range[0] <= v <= self.amber_range[1]:
            return FlagLevel.AMBER
        return FlagLevel.RED

    def _eval_categorical(self, value: object) -> FlagLevel:
        v = str(value).lower()
        if self.green and v in self.green:
            return FlagLevel.GREEN
        if self.amber and v in self.amber:
            return FlagLevel.AMBER
        return FlagLevel.RED

    def _eval_boolean(self, value: object) -> FlagLevel:
        return FlagLevel.GREEN if bool(value) == self.expected else self.on_mismatch


class Playbook(BaseModel):
    """The full set of rules, indexed by contract type."""

    rules_by_type: dict[ContractType, list[PlaybookRule]]

    def rules_for(self, contract_type: ContractType) -> list[PlaybookRule]:
        return self.rules_by_type.get(contract_type, [])


def evaluate(terms: ExtractedTerms, playbook: Playbook) -> list[Flag]:
    """Grade every applicable position. The pure core of the assistant.

    Iterates the rules for the contract's type, reads the corresponding field
    off the extracted terms, and produces one :class:`Flag` per rule.
    """
    flags: list[Flag] = []
    for rule in playbook.rules_for(terms.contract_type):
        value = getattr(terms, rule.field, None)
        level = rule.evaluate(value)
        flags.append(
            Flag(
                field=rule.field,
                level=level,
                extracted_value=_display(value),
                expectation=rule.description,
                rationale=_rationale(rule, value, level),
            )
        )
    return flags


def _display(value: object) -> object:
    if value == float("inf"):
        return "unlimited / perpetual"
    return value


def _rationale(rule: PlaybookRule, value: object, level: FlagLevel) -> str:
    if value is None:
        return f"Position not found in document (default policy: {level.value})."
    if level is FlagLevel.GREEN:
        return "Matches the standard position."
    return f"Deviates from standard: {rule.description.lower()}."
