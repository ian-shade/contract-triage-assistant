"""Application service: assemble the reviewer brief from pipeline outputs."""

from __future__ import annotations

from ...domain.enums import ContractType, RiskRating
from ...domain.models import Flag, Redline, ReviewBrief


class ReviewBriefBuilder:
    @staticmethod
    def build(
        *,
        source_name: str,
        contract_type: ContractType,
        flags: list[Flag],
        redlines: list[Redline],
        extracted_by: str,
    ) -> ReviewBrief:
        return ReviewBrief(
            source_name=source_name,
            contract_type=contract_type,
            risk_rating=ReviewBriefBuilder._rate(flags),
            flags=tuple(flags),
            redlines=tuple(redlines),
            extracted_by=extracted_by,
        )

    @staticmethod
    def _rate(flags: list[Flag]) -> RiskRating:
        """Document risk == the most severe flag present."""
        if not flags:
            return RiskRating.LOW
        worst = max(flags, key=lambda f: f.level.severity).level
        return RiskRating.from_flag_level(worst)
