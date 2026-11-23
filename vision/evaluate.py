"""Score vision predictions against recorded labels."""

from __future__ import annotations

import argparse
import csv
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path

from cube_solver import config as solver_config
from vision import metrics
from vision.pipeline import sample_state, assemble

__all__ = (
    "evaluate_state",
    "load_labels",
    "load_splits",
    "main",
    "parse_args",
    "select_states",
    "write_summary",
)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", action="append", default=[], metavar="STATE_ID")
    parser.add_argument(
        "--split",
        choices=[item.value for item in solver_config.Split],
        default=None,
    )
    parser.add_argument(
        "--method",
        choices=("anchors", "kmeans", "hungarian"),
        default="anchors",
    )
    parser.add_argument("--output", type=Path, default=None, metavar="PATH")
    return parser.parse_args(argv)


def load_labels() -> dict[str, str]:
    """Return state_id -> facelet_string from the recorded labels."""
    with solver_config.LABELS_CSV.open(newline="", encoding="utf-8") as handle:
        return {
            row["state_id"]: row["facelet_string"]
            for row in csv.DictReader(handle)
            if row.get("status") != solver_config.Status.DISCARDED
        }


def load_splits() -> dict[str, str]:
    """Return state_id -> split from the frozen plan."""
    with solver_config.PLAN_CSV.open(newline="", encoding="utf-8") as handle:
        return {row["state_id"]: row["split"] for row in csv.DictReader(handle)}


def select_states(
    labels: Mapping[str, str],
    splits: Mapping[str, str],
    *,
    state_ids: Sequence[str],
    split: str | None,
) -> list[str]:
    """Resolve explicit state ids or a split filter into a sorted list."""
    if state_ids:
        missing = [state_id for state_id in state_ids if state_id not in labels]
        if missing:
            raise ValueError(f"unknown state ids: {', '.join(missing)}")
        return list(state_ids)
    return sorted(
        state_id
        for state_id in labels
        if split is None or splits.get(state_id) == split
    )


def evaluate_state(state_id: str, expected: str, *, method: str) -> metrics.StateMetrics:
    """Run the pipeline for one state and score its prediction."""
    face_stickers, centre_palette = sample_state(state_id)
    predicted = assemble(face_stickers, centre_palette, classify_method=method)
    sticker_accuracy = metrics.sticker_accuracy(predicted, expected)
    face_accuracy = metrics.face_accuracy(predicted, expected)
    valid_prediction = metrics.validate_state(predicted)
    return metrics.StateMetrics(
        state_id=state_id,
        predicted=predicted,
        expected=expected,
        exact=predicted == expected,
        sticker_accuracy=sticker_accuracy,
        face_accuracy=face_accuracy,
        valid_prediction=valid_prediction,
    )


def write_summary(summary: metrics.EvaluationSummary, output: Path | None) -> None:
    """Print the summary as JSON, or write it to *output*."""
    payload = json.dumps(asdict(summary), indent=2, sort_keys=True)
    if output is None:
        print(payload)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(payload + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the scorer over the selected states."""
    args = parse_args(argv)
    labels = load_labels()
    splits = load_splits()
    states = select_states(labels, splits, state_ids=args.state, split=args.split)
    if not states:
        raise ValueError("no states matched the selection")
    results = [
        evaluate_state(state_id, labels[state_id], method=args.method)
        for state_id in states
    ]
    write_summary(metrics.summarise(results), args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())