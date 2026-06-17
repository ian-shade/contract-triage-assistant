"""Tests for the stub adapters and the redline advisor service."""

from __future__ import annotations

from contract_triage.application.services.redline_advisor import RedlineAdvisor
from contract_triage.domain.enums import ContractType, FlagLevel
from contract_triage.domain.models import Flag, RedlinePrecedent
from contract_triage.infrastructure.llm.stub import StubClassifier, StubExtractor


def test_classifier_routes_nda_and_order_form():
    clf = StubClassifier()
    assert clf.classify("Mutual Non-Disclosure Agreement. Confidential Information ...") is ContractType.MUTUAL_NDA
    assert clf.classify("ORDER FORM. Services and Fees. Payment Terms within 30 days.") is ContractType.ORDER_FORM


def test_extractor_pulls_normalised_positions():
    text = (
        "MUTUAL NON-DISCLOSURE AGREEMENT. "
        "This Agreement shall have a term of 2 (two) years. "
        "The confidentiality obligations shall survive for a period of 3 years. "
        "Liability shall be capped at 12 months. "
        "Governed by the laws of England and Wales. "
        "Neither party may assign this Agreement without prior written consent."
    )
    terms = StubExtractor().extract(text, ContractType.MUTUAL_NDA)
    assert terms.term_years == 2
    assert terms.confidentiality_duration_years == 3
    assert terms.liability_cap_months == 12
    assert terms.governing_law == "england_wales"
    assert terms.mutual is True
    assert terms.assignment_requires_consent is True


class _FakeRetriever:
    """A fake implementing the RedlineRetriever port - no infra needed."""

    def retrieve(self, field, query, k=1):
        if field == "governing_law":
            return [RedlinePrecedent(field=field, issue="foreign law",
                                     standard_position="E&W", suggested_language="Use England & Wales.")]
        return []


def test_advisor_skips_green_and_drafts_for_flags():
    advisor = RedlineAdvisor(_FakeRetriever())
    flags = [
        Flag(field="governing_law", level=FlagLevel.RED, expectation="E&W", rationale="bad"),
        Flag(field="term_years", level=FlagLevel.GREEN, expectation="<=3", rationale="ok"),
        Flag(field="mutual", level=FlagLevel.AMBER, expectation="mutual", rationale="silent"),
    ]
    redlines = advisor.advise(flags)
    fields = {r.field for r in redlines}
    assert fields == {"governing_law", "mutual"}  # green skipped
    gov = next(r for r in redlines if r.field == "governing_law")
    assert gov.precedent_matched is True
    mut = next(r for r in redlines if r.field == "mutual")
    assert mut.precedent_matched is False  # fake had no precedent -> generic fallback
