"""End-to-end smoke test: real samples through the full pipeline (stub mode)."""

from __future__ import annotations

from pathlib import Path

import pytest

from contract_triage.domain.enums import ContractType, RiskRating
from contract_triage.infrastructure.config.factory import PipelineConfig, build_pipeline
from contract_triage.infrastructure.documents.loader import FileDocumentLoader

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "contracts"


@pytest.fixture(scope="module")
def pipeline():
    pipe, _ = build_pipeline(PipelineConfig(force_stub=True))
    return pipe


def _run(pipeline, name):
    text = FileDocumentLoader().load(str(SAMPLES / name))
    return pipeline.run(text=text, source_name=name)


def test_clean_nda_is_low_risk_no_redlines(pipeline):
    brief = _run(pipeline, "nda_clean.txt")
    assert brief.contract_type is ContractType.MUTUAL_NDA
    assert brief.risk_rating is RiskRating.LOW
    assert brief.redlines == ()
    assert brief.items_for_human == ()


def test_uncapped_liability_is_high_risk_with_redline(pipeline):
    brief = _run(pipeline, "of_uncapped_liability.txt")
    assert brief.contract_type is ContractType.ORDER_FORM
    assert brief.risk_rating is RiskRating.HIGH
    liab = [f for f in brief.items_for_human if f.field == "liability_cap_months"]
    assert liab and liab[0].level.value == "red"
    assert any(r.field == "liability_cap_months" and r.precedent_matched for r in brief.redlines)


def test_one_sided_nda_flags_mutual_and_liability(pipeline):
    brief = _run(pipeline, "nda_one_sided.txt")
    flagged = {f.field for f in brief.items_for_human}
    assert {"mutual", "liability_cap_months"} <= flagged


def test_amber_only_document_rates_medium(pipeline):
    # Regression: document risk must reflect the most severe flag by severity,
    # not lexical enum ordering. An all-amber NDA is MEDIUM, never LOW.
    brief = _run(pipeline, "nda_eu_silent_assignment.txt")
    assert brief.counts["red"] == 0
    assert brief.counts["amber"] == 3
    assert brief.risk_rating is RiskRating.MEDIUM
