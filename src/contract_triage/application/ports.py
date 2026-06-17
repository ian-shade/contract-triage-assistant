"""Ports: the abstract capabilities the application needs from the outside world.

Defined as :class:`typing.Protocol` so adapters are bound *structurally* - the
infrastructure layer depends on the application layer, never the reverse
(the dependency-inversion principle). The pipeline is built against these
interfaces and never imports a concrete adapter.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..domain.enums import ContractType
from ..domain.models import ExtractedTerms, RedlinePrecedent


@runtime_checkable
class DocumentLoader(Protocol):
    """Turns a path/handle into plain contract text."""

    def load(self, source: str) -> str: ...


@runtime_checkable
class ContractClassifier(Protocol):
    """Decides which playbook applies."""

    def classify(self, text: str) -> ContractType: ...


@runtime_checkable
class TermExtractor(Protocol):
    """Pulls normalised commercial positions out of contract text."""

    def extract(self, text: str, contract_type: ContractType) -> ExtractedTerms: ...

    @property
    def name(self) -> str:
        """Identifier recorded on the brief (e.g. 'anthropic', 'stub')."""
        ...


@runtime_checkable
class RedlineRetriever(Protocol):
    """Finds the most relevant past edit for a flagged position (RAG)."""

    def retrieve(self, field: str, query: str, k: int = 1) -> list[RedlinePrecedent]: ...
