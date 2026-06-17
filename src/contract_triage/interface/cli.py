"""Command-line entrypoint.

    python -m contract_triage.interface.cli data/contracts/of_long_payment.txt

Prints the reviewer brief as plain text. Uses the real model if ANTHROPIC_API_KEY
is set, otherwise the deterministic stub.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ..domain.models import ReviewBrief
from ..infrastructure.config.factory import build_pipeline
from ..infrastructure.documents.loader import FileDocumentLoader

_ICON = {"green": "[ OK ]", "amber": "[WARN]", "red": "[ RED]"}


def render(brief: ReviewBrief) -> str:
    lines = [
        "=" * 64,
        f"CONTRACT TRIAGE BRIEF  -  {brief.source_name}",
        "=" * 64,
        f"Type:        {brief.contract_type.value}",
        f"Risk rating: {brief.risk_rating.value.upper()}",
        f"Extracted by: {brief.extracted_by}",
        f"Flags:       {brief.counts['red']} red / {brief.counts['amber']} amber / {brief.counts['green']} green",
        "",
        "NEEDS A HUMAN:" if brief.items_for_human else "Nothing requires human review - clear to proceed.",
    ]
    for flag in brief.items_for_human:
        lines.append(f"  {_ICON[flag.level.value]} {flag.field}: {flag.rationale}")
        lines.append(f"         value={flag.extracted_value!r} | standard: {flag.expectation}")

    if brief.redlines:
        lines += ["", "SUGGESTED REDLINES:"]
        for rl in brief.redlines:
            tag = "precedent" if rl.precedent_matched else "no precedent"
            lines.append(f"  - {rl.field} ({rl.flag_level.value}, {tag}): {rl.issue}")
            lines.append(f"      -> {rl.suggested_language.strip()}")
    lines.append("=" * 64)
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Triage a commercial contract.")
    parser.add_argument("path", type=Path, help="Path to a .txt or .pdf contract")
    args = parser.parse_args()

    pipeline, mode = build_pipeline()
    text = FileDocumentLoader().load(str(args.path))
    brief = pipeline.run(text=text, source_name=args.path.name)
    print(render(brief))
    print(f"(engine mode: {mode})")


if __name__ == "__main__":
    main()
