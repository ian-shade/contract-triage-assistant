"""Application service: propose concrete redlines for flagged positions.

This is the "edits we've seen before" capability. For every position a human
needs to act on, it retrieves the closest precedent from the team's redline
history and surfaces the language they have used previously, rather than
inventing wording from scratch.
"""

from __future__ import annotations

from ...domain.enums import FlagLevel
from ...domain.models import Flag, Redline
from ..ports import RedlineRetriever


class RedlineAdvisor:
    def __init__(self, retriever: RedlineRetriever) -> None:
        self._retriever = retriever

    def advise(self, flags: list[Flag]) -> list[Redline]:
        """Draft a redline for each amber/red flag; greens need no action."""
        redlines: list[Redline] = []
        for flag in flags:
            if flag.level is FlagLevel.GREEN:
                continue
            redlines.append(self._draft(flag))
        return redlines

    def _draft(self, flag: Flag) -> Redline:
        matches = self._retriever.retrieve(field=flag.field, query=flag.expectation, k=1)
        if matches:
            precedent = matches[0]
            return Redline(
                field=flag.field,
                flag_level=flag.level,
                issue=precedent.issue,
                suggested_language=precedent.suggested_language,
                precedent_matched=True,
            )
        # Fallback: no precedent on file - flag for bespoke human drafting.
        return Redline(
            field=flag.field,
            flag_level=flag.level,
            issue=flag.rationale,
            suggested_language=(
                f"No precedent on file for '{flag.field}'. "
                f"Manual drafting required to meet: {flag.expectation}."
            ),
            precedent_matched=False,
        )
