"""Eval entrypoint.

    python -m evals.run_eval

Prints the headline metrics, writes a confusion-matrix plot and a results
summary into ``evals/results/`` so they can be dropped straight into the
write-up or shared.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless
import matplotlib.pyplot as plt  # noqa: E402

from .harness import run  # noqa: E402
from .metrics import LEVELS  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"


def main() -> None:
    report = run()
    RESULTS.mkdir(exist_ok=True)

    summary = report.as_dict()
    print("\n=== Contract Triage - Engine Evaluation ===")
    for k, v in summary.items():
        print(f"  {k:<26} {v}")
    if report.misses:
        print("\n  Disagreements vs. ground truth:")
        for m in report.misses:
            print(f"    - {m['contract']}::{m['field']}  expected={m['expected']} got={m['got']}")
    else:
        print("\n  No disagreements with ground truth on this corpus.")

    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _plot_confusion(report.confusion, RESULTS / "confusion_matrix.png")
    print(f"\n  Artifacts written to {RESULTS}/  (summary.json, confusion_matrix.png)\n")


def _plot_confusion(matrix: list[list[int]], out: Path) -> None:
    fig, ax = plt.subplots(figsize=(4.5, 4))
    ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(LEVELS)), labels=[l.title() for l in LEVELS])
    ax.set_yticks(range(len(LEVELS)), labels=[l.title() for l in LEVELS])
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Ground truth")
    ax.set_title("Flag-level confusion matrix")
    for i in range(len(LEVELS)):
        for j in range(len(LEVELS)):
            ax.text(j, i, matrix[i][j], ha="center", va="center",
                    color="white" if matrix[i][j] > max(max(r) for r in matrix) / 2 else "black")
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    main()
