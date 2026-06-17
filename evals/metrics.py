"""Evaluation metrics for the triage engine.

The design choice that matters here: RED is treated as the positive class and we
report **recall on RED separately**, because the costly failure mode is a *false
negative* - a genuinely bad clause waved through as acceptable. A false positive
(flagging a fine clause) only costs a lawyer a few seconds. So recall on RED is
the headline number, not overall accuracy.
"""

from __future__ import annotations

from dataclasses import dataclass

from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

LEVELS = ["green", "amber", "red"]


@dataclass
class EvalReport:
    n_contracts: int
    n_positions: int
    classification_accuracy: float
    flag_accuracy: float
    red_precision: float
    red_recall: float
    red_f1: float
    confusion: list[list[int]]  # rows=true, cols=pred, order = LEVELS
    misses: list[dict]  # individual disagreements, for inspection

    def as_dict(self) -> dict:
        return {
            "contracts_evaluated": self.n_contracts,
            "positions_evaluated": self.n_positions,
            "classification_accuracy": round(self.classification_accuracy, 3),
            "flag_accuracy": round(self.flag_accuracy, 3),
            "red_precision": round(self.red_precision, 3),
            "red_recall": round(self.red_recall, 3),
            "red_f1": round(self.red_f1, 3),
        }


def score(
    *,
    true_types: list[str],
    pred_types: list[str],
    true_levels: list[str],
    pred_levels: list[str],
    misses: list[dict],
) -> EvalReport:
    cls_acc = _accuracy(true_types, pred_types)
    flag_acc = _accuracy(true_levels, pred_levels)

    # Red-as-positive precision/recall/F1.
    p, r, f1, _ = precision_recall_fscore_support(
        true_levels, pred_levels, labels=["red"], average="micro", zero_division=0
    )
    cm = confusion_matrix(true_levels, pred_levels, labels=LEVELS).tolist()

    return EvalReport(
        n_contracts=len(true_types),
        n_positions=len(true_levels),
        classification_accuracy=cls_acc,
        flag_accuracy=flag_acc,
        red_precision=float(p),
        red_recall=float(r),
        red_f1=float(f1),
        confusion=cm,
        misses=misses,
    )


def _accuracy(true: list[str], pred: list[str]) -> float:
    if not true:
        return 0.0
    correct = sum(t == p for t, p in zip(true, pred))
    return correct / len(true)
