"""Composition root.

The one place concrete adapters are chosen and injected into the use case.
Selecting the real model vs the offline stub happens here and nowhere else, so
the application and domain layers stay free of environment concerns.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ...application.pipeline import TriagePipeline
from ...application.ports import ContractClassifier, TermExtractor
from ..retrieval.tfidf import TfidfRedlineRetriever
from .loaders import load_playbook, load_precedents

_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_PLAYBOOK = _ROOT / "config" / "playbook.yaml"
DEFAULT_PRECEDENTS = _ROOT / "data" / "redline_history" / "precedents.yaml"


@dataclass
class PipelineConfig:
    playbook_path: Path = DEFAULT_PLAYBOOK
    precedents_path: Path = DEFAULT_PRECEDENTS
    force_stub: bool = False  # tests/eval pin determinism regardless of env


def _select_llm(force_stub: bool) -> tuple[ContractClassifier, TermExtractor, str]:
    """Return (classifier, extractor, mode). Real model if a key is present."""
    if not force_stub and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            from ..llm.anthropic_client import AnthropicLLM

            llm = AnthropicLLM()
            return llm, llm, "anthropic"
        except Exception:  # pragma: no cover - any SDK/auth issue -> safe fallback
            pass
    from ..llm.stub import StubClassifier, StubExtractor

    return StubClassifier(), StubExtractor(), "stub"


def build_pipeline(config: PipelineConfig | None = None) -> tuple[TriagePipeline, str]:
    """Construct a ready-to-run pipeline. Returns (pipeline, mode)."""
    config = config or PipelineConfig()
    classifier, extractor, mode = _select_llm(config.force_stub)
    pipeline = TriagePipeline(
        classifier=classifier,
        extractor=extractor,
        playbook=load_playbook(config.playbook_path),
        retriever=TfidfRedlineRetriever(load_precedents(config.precedents_path)),
    )
    return pipeline, mode
