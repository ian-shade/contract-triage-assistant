"""Domain models: the structured vocabulary the pipeline speaks in.

`ExtractedTerms` is the boundary object between the (LLM-backed) extraction
adapter and the deterministic playbook engine. Keeping it a typed, validated
model means the engine never has to parse free text - it only reasons over
normalised values.

Normalisation conventions for unbounded positions:
    * ``float("inf")`` represents "perpetual" / "indefinite" / "uncapped".
      This lets ordinary numeric comparisons (``inf > 5`` -> red) work without
      special-casing perpetual terms throughout the engine.
    * ``None`` represents "not found / not specified" and is handled explicitly
      by each playbook rule via its ``missing`` policy.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from .enums import ContractType, FlagLevel, RiskRating

PERPETUAL = float("inf")  # sentinel for perpetual / uncapped positions


class ExtractedTerms(BaseModel):
    """Normalised commercial positions pulled from a contract.

    A superset model: NDA-only and order-form-only fields coexist, and each
    contract type's playbook simply ignores the fields it does not reference.
    """

    model_config = ConfigDict(frozen=True)

    contract_type: ContractType = ContractType.UNKNOWN

    # Shared positions
    governing_law: Optional[str] = None  # normalised: england_wales | eu | us | other
    liability_cap_months: Optional[float] = None  # inf == uncapped

    # NDA positions
    mutual: Optional[bool] = None
    term_years: Optional[float] = None  # inf == perpetual
    confidentiality_duration_years: Optional[float] = None  # inf == indefinite
    assignment_requires_consent: Optional[bool] = None

    # Order-form positions
    payment_terms_days: Optional[int] = None
    auto_renewal_notice_days: Optional[int] = None  # notice window to escape renewal
    termination_notice_days: Optional[int] = None


class Flag(BaseModel):
    """The assessment of one position against one playbook rule."""

    model_config = ConfigDict(frozen=True)

    field: str
    level: FlagLevel
    extracted_value: Optional[object] = None
    expectation: str  # human-readable playbook standard
    rationale: str  # why this level was assigned

    @property
    def needs_human(self) -> bool:
        return self.level is not FlagLevel.GREEN


class RedlinePrecedent(BaseModel):
    """A past edit the team has made - the institutional memory for RAG."""

    model_config = ConfigDict(frozen=True)

    field: str
    issue: str  # what was wrong (used as the retrieval document)
    standard_position: str
    suggested_language: str


class Redline(BaseModel):
    """A concrete amendment proposed for one flagged position."""

    model_config = ConfigDict(frozen=True)

    field: str
    flag_level: FlagLevel
    issue: str
    suggested_language: str
    precedent_matched: bool  # True if drawn from redline history, False if generic


class ReviewBrief(BaseModel):
    """The one-page output a lawyer reads on Monday morning."""

    model_config = ConfigDict(frozen=True)

    source_name: str
    contract_type: ContractType
    risk_rating: RiskRating
    flags: tuple[Flag, ...]
    redlines: tuple[Redline, ...]
    extracted_by: str  # which extraction adapter produced the terms

    @property
    def items_for_human(self) -> tuple[Flag, ...]:
        """Amber/red flags, most severe first - the human's worklist."""
        return tuple(
            sorted(
                (f for f in self.flags if f.needs_human),
                key=lambda f: f.level.severity,
                reverse=True,
            )
        )

    @property
    def counts(self) -> dict[str, int]:
        out = {level.value: 0 for level in FlagLevel}
        for f in self.flags:
            out[f.level.value] += 1
        return out
