"""Eval harness: run the pipeline over the labelled corpus and gather predictions.

Pinned to the deterministic stub (``force_stub=True``) so results are exactly
reproducible on any machine with no API key. This evaluates the decision engine
(classification routing + playbook grading + flag aggregation). Extraction
fidelity against the real model is a separate, future component eval - see
WRITEUP.md.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from contract_triage.infrastructure.config.factory import PipelineConfig, build_pipeline
from contract_triage.infrastructure.documents.loader import FileDocumentLoader

from .metrics import EvalReport, score

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "data" / "contracts"
LABELS = ROOT / "data" / "eval" / "labels.yaml"


def run() -> EvalReport:
    labels = yaml.safe_load(LABELS.read_text(encoding="utf-8"))
    pipeline, _ = build_pipeline(PipelineConfig(force_stub=True))
    loader = FileDocumentLoader()

    true_types, pred_types = [], []
    true_levels, pred_levels, misses = [], [], []

    for filename, spec in sorted(labels.items()):
        text = loader.load(str(CONTRACTS / filename))
        brief = pipeline.run(text=text, source_name=filename)

        true_types.append(spec["contract_type"])
        pred_types.append(brief.contract_type.value)

        predicted = {f.field: f.level.value for f in brief.flags}
        for field, expected_level in spec["flags"].items():
            got = predicted.get(field, "MISSING")
            true_levels.append(expected_level)
            pred_levels.append(got)
            if got != expected_level:
                misses.append(
                    {"contract": filename, "field": field, "expected": expected_level, "got": got}
                )

    return score(
        true_types=true_types,
        pred_types=pred_types,
        true_levels=true_levels,
        pred_levels=pred_levels,
        misses=misses,
    )
