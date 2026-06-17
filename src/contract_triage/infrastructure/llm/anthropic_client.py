"""Anthropic-backed classifier + extractor (production adapter).

Implements the same ``ContractClassifier`` / ``TermExtractor`` ports as the stub,
so swapping it in happens entirely at the composition root. It asks the model to
return JSON conforming to :class:`ExtractedTerms`, then validates with Pydantic -
the model's output never enters the system unvalidated.

Used automatically when ``ANTHROPIC_API_KEY`` is set; otherwise the factory falls
back to the stub. Kept deliberately small: classification and extraction are the
only two steps that genuinely need a model.
"""

from __future__ import annotations

import json
import os
from typing import Optional

from ...domain.enums import ContractType
from ...domain.models import PERPETUAL, ExtractedTerms

_FAST_MODEL = "claude-haiku-4-5-20251001"  # cheap: classify + extract
_EXTRACT_SCHEMA_HINT = """
Return ONLY a JSON object with these keys (use null if not stated):
  governing_law: one of "england_wales" | "eu" | "us" | "other"
  liability_cap_months: number of months of fees the cap equals, or "uncapped"
  mutual: boolean (are obligations mutual / two-way?)
  term_years: number, or "perpetual"
  confidentiality_duration_years: number, or "perpetual"
  assignment_requires_consent: boolean
  payment_terms_days: integer
  auto_renewal_notice_days: integer (notice required to avoid auto-renewal)
  termination_notice_days: integer
No prose, no markdown fences.
""".strip()


class AnthropicLLM:
    """Holds one client; exposes classify + extract via small prompts."""

    def __init__(self, model: str = _FAST_MODEL) -> None:
        import anthropic  # deferred: optional dependency

        self._client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self._model = model

    @property
    def name(self) -> str:
        return "anthropic"

    def classify(self, text: str) -> ContractType:
        prompt = (
            "Classify this contract as exactly one of: mutual_nda, order_form, unknown. "
            "Reply with the label only.\n\n" + text[:6000]
        )
        label = self._complete(prompt).strip().lower()
        try:
            return ContractType(label)
        except ValueError:
            return ContractType.UNKNOWN

    def extract(self, text: str, contract_type: ContractType) -> ExtractedTerms:
        prompt = f"{_EXTRACT_SCHEMA_HINT}\n\nCONTRACT:\n{text[:12000]}"
        raw = self._complete(prompt)
        data = self._coerce(json.loads(_strip_fences(raw)))
        return ExtractedTerms(contract_type=contract_type, **data)

    def _complete(self, prompt: str) -> str:
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in msg.content if block.type == "text")

    @staticmethod
    def _coerce(data: dict) -> dict:
        """Map the model's loose values onto the strict ExtractedTerms schema."""
        def num(v: object) -> Optional[float]:
            if v is None:
                return None
            if isinstance(v, str) and v.strip().lower() in {"perpetual", "uncapped", "indefinite"}:
                return PERPETUAL
            try:
                return float(v)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                return None

        return {
            "governing_law": data.get("governing_law"),
            "liability_cap_months": num(data.get("liability_cap_months")),
            "mutual": data.get("mutual"),
            "term_years": num(data.get("term_years")),
            "confidentiality_duration_years": num(data.get("confidentiality_duration_years")),
            "assignment_requires_consent": data.get("assignment_requires_consent"),
            "payment_terms_days": _opt_int(data.get("payment_terms_days")),
            "auto_renewal_notice_days": _opt_int(data.get("auto_renewal_notice_days")),
            "termination_notice_days": _opt_int(data.get("termination_notice_days")),
        }


def _opt_int(v: object) -> Optional[int]:
    try:
        return int(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _strip_fences(s: str) -> str:
    return s.replace("```json", "").replace("```", "").strip()
