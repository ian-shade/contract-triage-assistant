"""Deterministic, offline stand-in for the LLM classify/extract steps.

Why this exists
---------------
The LLM is a *detail* behind the ``ContractClassifier`` and ``TermExtractor``
ports. This adapter implements those ports with transparent regex/keyword logic
so that:

    1. the entire pipeline, the demo, the tests and the eval run with **no API
       key and no network** - clone-and-run for any reviewer;
    2. the eval measures the deterministic decision engine (classification +
       playbook) reproducibly, not the variance of a model.

In production the :class:`AnthropicExtractor` is swapped in at the composition
root with zero changes to the application layer. Extraction *fidelity* is the
thing to evaluate against the real model - see WRITEUP.md.
"""

from __future__ import annotations

import re
from typing import Optional

from ...domain.enums import ContractType
from ...domain.models import PERPETUAL, ExtractedTerms

_PERPETUAL_WORDS = re.compile(r"\b(perpetu\w+|indefinite\w*|in perpetuity)\b", re.I)
_UNCAPPED_WORDS = re.compile(
    r"\b(unlimited liability|liability shall not be limited|without limitation of liability|no cap on)\b",
    re.I,
)


def _normalise_law(text: str) -> Optional[str]:
    t = text.lower()
    m = re.search(r"govern(?:ed|ing)[^.]*?laws? of ([^.,;]+)", t)
    region = m.group(1).strip() if m else t
    if "england" in region or "wales" in region:
        return "england_wales"
    if any(k in region for k in ("ireland", "germany", "france", "netherlands", "spain", "european")):
        return "eu"
    if any(k in region for k in ("new york", "california", "delaware", "united states", "u.s", "usa")):
        return "us"
    return "other" if m else None


class StubClassifier:
    """Keyword classifier implementing the ``ContractClassifier`` port."""

    def classify(self, text: str) -> ContractType:
        t = text.lower()
        nda_score = sum(k in t for k in ("non-disclosure", "nda", "confidential information", "discloser"))
        of_score = sum(k in t for k in ("order form", "fees", "subscription", "payment terms", "services"))
        if nda_score == 0 and of_score == 0:
            return ContractType.UNKNOWN
        return ContractType.MUTUAL_NDA if nda_score >= of_score else ContractType.ORDER_FORM


class StubExtractor:
    """Regex extractor implementing the ``TermExtractor`` port."""

    @property
    def name(self) -> str:
        return "stub"

    def extract(self, text: str, contract_type: ContractType) -> ExtractedTerms:
        return ExtractedTerms(
            contract_type=contract_type,
            governing_law=_normalise_law(text),
            liability_cap_months=self._liability(text),
            mutual=self._mutual(text),
            term_years=self._term_years(text),
            confidentiality_duration_years=self._confidentiality(text),
            assignment_requires_consent=self._assignment(text),
            payment_terms_days=self._int_after(text, r"payment.{0,40}?within (\d+) days"),
            auto_renewal_notice_days=self._int_after(
                text, r"renew[^.]*?at least (\d+) days|renew[^.]*?(\d+) days"
            ),
            termination_notice_days=self._int_after(
                text, r"terminate[^.]*?(\d+) days|(\d+) days[^.]*?written notice"
            ),
        )

    # --- field parsers -------------------------------------------------
    @staticmethod
    def _mutual(text: str) -> Optional[bool]:
        if re.search(r"\b(one-way|unilateral)\b", text, re.I):
            return False
        if re.search(r"\bmutual\b", text, re.I):
            return True
        return None

    @staticmethod
    def _term_years(text: str) -> Optional[float]:
        m = re.search(r"(?:this agreement|agreement).{0,60}?(?:term|period) of (\d+)\s*(?:\(\w+\)\s*)?years?", text, re.I)
        if m:
            return float(m.group(1))
        if re.search(r"agreement.{0,40}?(?:remain in force|continue)\s+(?:in perpetuity|indefinitely)", text, re.I):
            return PERPETUAL
        return None

    @staticmethod
    def _confidentiality(text: str) -> Optional[float]:
        m = re.search(r"confidential\w*[^.]*?(?:survive|for a period of|remain[^.]*?for)\D{0,20}(\d+)\s*years?", text, re.I)
        if m:
            return float(m.group(1))
        if re.search(r"confidential\w*[^.]*?(?:" + _PERPETUAL_WORDS.pattern + r")", text, re.I):
            return PERPETUAL
        return None

    @staticmethod
    def _liability(text: str) -> Optional[float]:
        if _UNCAPPED_WORDS.search(text):
            return PERPETUAL
        m = re.search(r"liabilit\w+[^.]*?cap\w*[^.]*?(\d+)\s*months", text, re.I)
        if m:
            return float(m.group(1))
        return None

    @staticmethod
    def _assignment(text: str) -> Optional[bool]:
        if re.search(r"assign[^.]*?(?:freely|without (?:the other|prior))", text, re.I) and "consent" not in text.lower():
            return False
        if re.search(r"assign[^.]*?prior written consent", text, re.I):
            return True
        return None

    @staticmethod
    def _int_after(text: str, pattern: str) -> Optional[int]:
        m = re.search(pattern, text, re.I)
        if not m:
            return None
        for g in m.groups():
            if g:
                return int(g)
        return None
