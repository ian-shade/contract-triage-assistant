"""Loaders that turn YAML config into validated domain objects.

Config is data; these adapters are the only place that knows the YAML shape.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from ...domain.enums import ContractType
from ...domain.models import RedlinePrecedent
from ...domain.playbook import Playbook, PlaybookRule


def load_playbook(path: str | Path) -> Playbook:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    rules_by_type: dict[ContractType, list[PlaybookRule]] = {}
    for type_name, body in raw["contract_types"].items():
        rules_by_type[ContractType(type_name)] = [
            PlaybookRule(**_coerce_ranges(rule)) for rule in body["rules"]
        ]
    return Playbook(rules_by_type=rules_by_type)


def load_precedents(path: str | Path) -> list[RedlinePrecedent]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return [RedlinePrecedent(**entry) for entry in raw["precedents"]]


def _coerce_ranges(rule: dict) -> dict:
    """YAML lists -> tuples for the band ranges (Pydantic accepts either, but
    this keeps the domain model's tuple typing honest)."""
    out = dict(rule)
    for key in ("green_range", "amber_range"):
        if key in out and out[key] is not None:
            out[key] = tuple(out[key])
    return out
