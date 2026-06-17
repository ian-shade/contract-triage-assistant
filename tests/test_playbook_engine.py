"""Unit tests for the pure decision engine (no I/O, no LLM)."""

from __future__ import annotations

from contract_triage.domain.enums import ContractType, FlagLevel
from contract_triage.domain.models import PERPETUAL, ExtractedTerms
from contract_triage.domain.playbook import Playbook, PlaybookRule, evaluate


def test_numeric_rule_grades_low_better():
    rule = PlaybookRule(field="x", kind="numeric", description="d", green_max=3, amber_max=5)
    assert rule.evaluate(2) is FlagLevel.GREEN
    assert rule.evaluate(4) is FlagLevel.AMBER
    assert rule.evaluate(6) is FlagLevel.RED
    assert rule.evaluate(PERPETUAL) is FlagLevel.RED  # inf == perpetual handled naturally


def test_band_rule():
    rule = PlaybookRule(field="x", kind="band", description="d",
                        green_range=(16, 30), amber_range=(31, 45))
    assert rule.evaluate(30) is FlagLevel.GREEN
    assert rule.evaluate(45) is FlagLevel.AMBER
    assert rule.evaluate(75) is FlagLevel.RED
    assert rule.evaluate(10) is FlagLevel.RED  # too short is also bad


def test_categorical_and_boolean_rules():
    cat = PlaybookRule(field="law", kind="categorical", description="d",
                       green=["england_wales"], amber=["eu"])
    assert cat.evaluate("england_wales") is FlagLevel.GREEN
    assert cat.evaluate("eu") is FlagLevel.AMBER
    assert cat.evaluate("us") is FlagLevel.RED

    boolean = PlaybookRule(field="mutual", kind="boolean", description="d",
                           expected=True, on_mismatch=FlagLevel.RED)
    assert boolean.evaluate(True) is FlagLevel.GREEN
    assert boolean.evaluate(False) is FlagLevel.RED


def test_missing_value_uses_policy():
    rule = PlaybookRule(field="x", kind="numeric", description="d",
                        green_max=3, missing=FlagLevel.RED)
    assert rule.evaluate(None) is FlagLevel.RED


def test_evaluate_only_runs_rules_for_contract_type():
    playbook = Playbook(rules_by_type={
        ContractType.MUTUAL_NDA: [
            PlaybookRule(field="mutual", kind="boolean", description="must be mutual",
                         expected=True, on_mismatch=FlagLevel.RED),
        ]
    })
    terms = ExtractedTerms(contract_type=ContractType.MUTUAL_NDA, mutual=False)
    flags = evaluate(terms, playbook)
    assert len(flags) == 1
    assert flags[0].field == "mutual"
    assert flags[0].level is FlagLevel.RED
    assert flags[0].needs_human
