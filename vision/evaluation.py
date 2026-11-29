"""Evaluate the detector and the baseline over every split and render a report."""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from cube_solver import config as dataset_config
from cube_solver import dataio
from vision import baseline, classify, config, metrics, pipeline, splits

JSON_PATH: Path = config.DATA_DIR / "qa" / "eval.json"

#: Enough to keep every failing face in the JSON; the markdown shows the first 20.
FAILURE_LIMIT: int = 1000

#: Lighting values that come from the enum. Anything else is free text from
#: before the column was constrained, and is labelled as legacy.
KNOWN_LIGHTING: frozenset[str] = frozenset(
    member.value for member in dataset_config.Lighting
)

Runner = Callable[[Mapping[str, str]], metrics.StateResult]


def _classify_faces(
    face_stickers: Mapping[str, list],
    palette: Mapping[str, Any],
) -> dict[str, str]:
    """Label the detected faces.

    With all six faces present this is the shipped assembly, so the report
    measures production exactly. A partial state has no shipped output, so each
    remaining face is assigned on its own with the same classifier.
    """
    if set(face_stickers) == set(config.FACES):
        assembled = pipeline.assemble(dict(face_stickers), dict(palette), "hungarian")
        return {
            face: assembled[index * metrics.STICKERS_PER_FACE:
                            (index + 1) * metrics.STICKERS_PER_FACE]
            for index, face in enumerate(config.FACES)
        }

    return {
        face: "".join(classify.classify_hungarian(stickers, dict(palette)))
        for face, stickers in face_stickers.items()
    }


def run_detector(
    row: Mapping[str, str],
    options: pipeline.DetectorOptions = pipeline.DEFAULT_OPTIONS,
) -> metrics.StateResult:
    """Detect and classify one state, keeping the faces that failed."""
    face_stickers, palette, stages, failed_faces = pipeline.sample_state_partial(
        row["state_id"], options
    )
    predicted = _classify_faces(face_stickers, palette) if face_stickers else {}
    return metrics.StateResult(
        state_id=row["state_id"],
        expected=row["facelet_string"],
        predicted=predicted,
        failed_faces=tuple(failed_faces),
        stages=stages,
    )


def run_baseline(row: Mapping[str, str]) -> metrics.StateResult:
    """Score one state with the fixed centre crop."""
    face_stickers, palette = baseline.sample_state_fixed_crop(row["state_id"])
    assembled = pipeline.assemble(face_stickers, palette, "hungarian")
    predicted = {
        face: assembled[index * metrics.STICKERS_PER_FACE:
                        (index + 1) * metrics.STICKERS_PER_FACE]
        for index, face in enumerate(config.FACES)
    }
    return metrics.StateResult(
        state_id=row["state_id"],
        expected=row["facelet_string"],
        predicted=predicted,
        failed_faces=(),
        stages={face: "fixed-crop" for face in config.FACES},
    )


def evaluate_split(
    name: str,
    rows: Mapping[str, Mapping[str, str]],
    runner: Runner,
) -> tuple[list[metrics.StateResult], metrics.Summary]:
    """Run *runner* over the collected ids of one split."""
    ids = splits.collected(splits.SPLITS[name], rows)
    results = [runner(rows[state_id]) for state_id in ids]
    return results, metrics.summarize(results)


def condition_table(
    results: Sequence[metrics.StateResult],
    rows: Mapping[str, Mapping[str, str]],
) -> list[dict[str, Any]]:
    """One row per lighting value, with sticker accuracy and state count."""
    groups: dict[str, list[metrics.StateResult]] = {}
    for result in results:
        lighting = rows[result.state_id]["lighting"].strip()
        if not lighting:
            lighting = "unrecorded"
        elif lighting not in KNOWN_LIGHTING:
            lighting = f"legacy: {lighting}"
        groups.setdefault(lighting, []).append(result)

    table: list[dict[str, Any]] = []
    for lighting, group in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        summary = metrics.summarize(group)
        table.append(
            {
                "lighting": lighting,
                "states": summary.states,
                "stickers_correct": summary.stickers_correct,
                "stickers_total": summary.stickers_total,
                "exact_states": summary.exact_states,
                "failed_faces": summary.failed_faces,
            }
        )
    return table


def _fraction(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "n/a"
    return f"{numerator}/{denominator} ({100.0 * numerator / denominator:.1f}%)"


def _interval(bounds: Sequence[float]) -> str:
    low, high = bounds
    return f"{100.0 * low:.1f} to {100.0 * high:.1f}"


def _method_rows(section: Mapping[str, Any]) -> list[str]:
    lines = ["| method | stickers | faces | exact states | 95% CI stickers |",
             "| --- | --- | --- | --- | --- |"]
    for label, key in (("detector", "detector"), ("fixed crop", "baseline")):
        summary = section[key]["summary"]
        lines.append(
            "| {} | {} | {} | {} | {} |".format(
                label,
                _fraction(summary["stickers_correct"], summary["stickers_total"]),
                _fraction(summary["faces_correct"], summary["faces_total"]),
                _fraction(summary["exact_states"], summary["states"]),
                _interval(section[key]["ci"]["stickers"]),
            )
        )
    return lines


def _condition_rows(conditions: Sequence[Mapping[str, Any]]) -> list[str]:
    lines = ["| lighting | states | stickers | exact states | failed faces |",
             "| --- | --- | --- | --- | --- |"]
    for condition in conditions:
        lines.append(
            "| {} | {} | {} | {} | {} |".format(
                condition["lighting"],
                condition["states"],
                _fraction(condition["stickers_correct"], condition["stickers_total"]),
                _fraction(condition["exact_states"], condition["states"]),
                condition["failed_faces"],
            )
        )
    return lines


def _confusion_rows(entries: Sequence[Mapping[str, Any]]) -> list[str]:
    labels = list(metrics.FACES) + [metrics.FAILED]
    counts = {(entry["expected"], entry["predicted"]): entry["count"] for entry in entries}

    lines = ["| expected | " + " | ".join(labels) + " |",
             "| --- |" + " --- |" * len(labels)]
    for expected_letter in metrics.FACES:
        cells = [str(counts.get((expected_letter, predicted), 0)) for predicted in labels]
        lines.append(f"| {expected_letter} | " + " | ".join(cells) + " |")
    return lines


def _failure_rows(failures: Sequence[Mapping[str, Any]]) -> list[str]:
    lines = ["| state | face | score | got | expected |",
             "| --- | --- | --- | --- | --- |"]
    for failure in failures:
        lines.append(
            "| {} | {} | {}/9 | {} | {} |".format(
                failure["state_id"],
                failure["face"],
                failure["correct"],
                failure["got"] or "detection failed",
                failure["expected"],
            )
        )
    return lines


def render_markdown(payload: Mapping[str, Any]) -> str:
    """Metrics, per-condition table, baseline, confusion matrix, failure appendix."""
    lines: list[str] = ["# Cube state evaluation", ""]

    for name, section in payload["splits"].items():
        lines.append(f"## {name}")
        lines.append("")

        collected = section["collected"]
        planned = section["planned_missing"]
        if not collected:
            lines.append(f"no states collected, {len(planned)} planned")
            lines.append("")
            continue

        lines.append(
            f"{len(collected)} states collected, {len(planned)} planned-missing"
        )
        lines.append("")
        lines.extend(_method_rows(section))
        lines.append("")

        stages = section["detector"]["stages"]
        failed_faces = section["detector"]["summary"]["failed_faces"]
        detail = ", ".join(f"{stage} {count}" for stage, count in sorted(stages.items()))
        lines.append(f"detection paths: {detail}; failed {failed_faces} faces")
        lines.append("")

        lines.extend(_condition_rows(section["detector"]["conditions"]))
        lines.append("")

        lines.append("confusion, expected against predicted (stickers)")
        lines.append("")
        lines.extend(_confusion_rows(section["confusion"]))
        lines.append("")

        failures = section["detector"]["failures"][:20]
        if failures:
            lines.append(f"worst {len(failures)} faces")
            lines.append("")
            lines.extend(_failure_rows(failures))
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_json(path: Path, payload: Mapping[str, Any]) -> None:
    """Write the payload as JSON, creating the parent directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _split_payload(
    name: str,
    rows: Mapping[str, Mapping[str, str]],
) -> dict[str, Any]:
    ids = splits.collected(splits.SPLITS[name], rows)
    planned = splits.missing(splits.SPLITS[name], rows)
    if not ids:
        return {"collected": [], "planned_missing": planned}

    detector_results, detector_summary = evaluate_split(name, rows, run_detector)
    baseline_results, baseline_summary = evaluate_split(name, rows, run_baseline)

    stages = Counter(
        stage for result in detector_results for stage in result.stages.values()
    )
    confusion_counts = metrics.confusion(detector_results)

    return {
        "collected": ids,
        "planned_missing": planned,
        "detector": {
            "summary": asdict(detector_summary),
            "ci": {
                "stickers": metrics.bootstrap_ci(detector_summary.per_state_stickers),
                "faces": metrics.bootstrap_ci(detector_summary.per_state_faces),
                "exact": metrics.bootstrap_ci(detector_summary.per_state_exact),
            },
            "stages": dict(stages),
            "conditions": condition_table(detector_results, rows),
            "failures": [asdict(failure) for failure in metrics.worst_faces(
                detector_results, limit=FAILURE_LIMIT
            )],
        },
        "baseline": {
            "summary": asdict(baseline_summary),
            "ci": {
                "stickers": metrics.bootstrap_ci(baseline_summary.per_state_stickers),
                "faces": metrics.bootstrap_ci(baseline_summary.per_state_faces),
                "exact": metrics.bootstrap_ci(baseline_summary.per_state_exact),
            },
        },
        "confusion": [
            {"expected": expected, "predicted": predicted, "count": count}
            for (expected, predicted), count in sorted(confusion_counts.items())
        ],
    }


def main() -> int:
    """Validate the dataset, evaluate both splits, print markdown, write JSON.

    Returns 1 without printing metrics when validation finds a problem.
    """
    rows_list = dataio.read_rows(dataset_config.LABELS_CSV, dataset_config.LABEL_COLUMNS)
    problems = splits.validate(rows_list) + splits.validate_provenance(rows_list)
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1

    rows = {row["state_id"]: row for row in rows_list}
    payload: dict[str, Any] = {
        "splits": {name: _split_payload(name, rows) for name in splits.SPLIT_ORDER}
    }

    print(render_markdown(payload))
    write_json(JSON_PATH, payload)
    return 0
