"""The TriagePipeline use case - the single entry point for triaging a contract.

It wires the steps together but owns no I/O itself: every external capability
arrives through a port, injected at construction (the composition root lives in
``infrastructure/config/factory.py``). This keeps the use case testable with
fakes and independent of Anthropic, file formats, or the retrieval backend.

    classify -> extract -> evaluate (playbook) -> advise (redlines) -> brief
"""

from __future__ import annotations

from ..domain import playbook as playbook_engine
from ..domain.models import ReviewBrief
from ..domain.playbook import Playbook
from .ports import ContractClassifier, RedlineRetriever, TermExtractor
from .services.brief_builder import ReviewBriefBuilder
from .services.redline_advisor import RedlineAdvisor


class TriagePipeline:
    def __init__(
        self,
        *,
        classifier: ContractClassifier,
        extractor: TermExtractor,
        playbook: Playbook,
        retriever: RedlineRetriever,
    ) -> None:
        self._classifier = classifier
        self._extractor = extractor
        self._playbook = playbook
        self._advisor = RedlineAdvisor(retriever)
        self._brief_builder = ReviewBriefBuilder()

    def run(self, *, text: str, source_name: str) -> ReviewBrief:
        contract_type = self._classifier.classify(text)
        terms = self._extractor.extract(text, contract_type)
        flags = playbook_engine.evaluate(terms, self._playbook)
        redlines = self._advisor.advise(flags)
        return self._brief_builder.build(
            source_name=source_name,
            contract_type=contract_type,
            flags=flags,
            redlines=redlines,
            extracted_by=self._extractor.name,
        )
