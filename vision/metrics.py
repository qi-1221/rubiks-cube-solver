"""Scoring, confidence intervals and failure accounting for one split.

Pure: no image loading, no printing, no file access, so every published number
can be recomputed without the dataset.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Mapping, Sequence

import numpy as np

FACES: Final[tuple[str, ...]] = ("U", "R", "F", "D", "L", "B")
STICKERS_PER_FACE: Final[int] = 9
STICKERS_PER_STATE: Final[int] = 54
RESAMPLES: Final[int] = 10_000
SEED: Final[int] = 0
PERCENTILES: Final[tuple[float, float]] = (2.5, 97.5)
FAILED: Final[str] = "failed"


@dataclass(frozen=True)
class StateResult:
    """One state's prediction. ``predicted`` holds only the faces that were found."""

    state_id: str
    expected: str
    predicted: Mapping[str, str]
    failed_faces: tuple[str, ...]
    stages: Mapping[str, str]


@dataclass(frozen=True)
class FaceFailure:
    """A face scoring below 9/9, for the report appendix."""

    state_id: str
    face: str
    correct: int
    got: str
    expected: str


@dataclass(frozen=True)
class Summary:
    """Totals for one split, plus the per-state fractions the bootstrap resamples."""

    states: int
    stickers_correct: int
    stickers_total: int
    faces_correct: int
    faces_total: int
    exact_states: int
    failed_states: int
    failed_faces: int
    per_state_stickers: tuple[float, ...]
    per_state_faces: tuple[float, ...]
    per_state_exact: tuple[float, ...]


def _expected_face(result: StateResult, index: int) -> str:
    start = index * STICKERS_PER_FACE
    return result.expected[start:start + STICKERS_PER_FACE]


def sticker_counts(result: StateResult) -> tuple[int, int]:
    """Correct stickers and 54. A failed face contributes 0 of its 9."""
    correct = 0
    for index, face in enumerate(FACES):
        got = result.predicted.get(face)
        if got is None:
            continue
        correct += sum(
            a == b for a, b in zip(got, _expected_face(result, index))
        )
    return correct, STICKERS_PER_STATE


def face_counts(result: StateResult) -> tuple[int, int]:
    """Correct faces and 6. A failed face counts as wrong, never dropped."""
    correct = 0
    for index, face in enumerate(FACES):
        got = result.predicted.get(face)
        if got is None:
            continue
        if got == _expected_face(result, index):
            correct += 1
    return correct, len(FACES)


def is_exact(result: StateResult) -> bool:
    """True when every face was found and all 54 stickers are right."""
    if result.failed_faces:
        return False
    return face_counts(result)[0] == len(FACES)


def summarize(results: Sequence[StateResult]) -> Summary:
    """Totals and per-state fractions. Raise ValueError on an empty sequence."""
    if not results:
        raise ValueError("cannot summarise an empty sequence of results")

    stickers_correct = 0
    faces_correct = 0
    exact_states = 0
    failed_states = 0
    failed_faces = 0
    per_stickers: list[float] = []
    per_faces: list[float] = []
    per_exact: list[float] = []

    for result in results:
        state_stickers, _ = sticker_counts(result)
        state_faces, _ = face_counts(result)
        exact = is_exact(result)

        stickers_correct += state_stickers
        faces_correct += state_faces
        exact_states += int(exact)
        failed_faces += len(result.failed_faces)
        failed_states += int(bool(result.failed_faces))

        per_stickers.append(state_stickers / STICKERS_PER_STATE)
        per_faces.append(state_faces / len(FACES))
        per_exact.append(1.0 if exact else 0.0)

    return Summary(
        states=len(results),
        stickers_correct=stickers_correct,
        stickers_total=len(results) * STICKERS_PER_STATE,
        faces_correct=faces_correct,
        faces_total=len(results) * len(FACES),
        exact_states=exact_states,
        failed_states=failed_states,
        failed_faces=failed_faces,
        per_state_stickers=tuple(per_stickers),
        per_state_faces=tuple(per_faces),
        per_state_exact=tuple(per_exact),
    )


def bootstrap_ci(
    values: Sequence[float],
    resamples: int = RESAMPLES,
    seed: int = SEED,
) -> tuple[float, float]:
    """Percentile interval, resampling states with replacement.

    Stickers inside one state are correlated, so the unit is the state. Two
    calls with the same seed return the same interval.
    """
    data = np.asarray(values, dtype=float)
    if data.size == 0:
        raise ValueError("cannot bootstrap an empty sequence")

    generator = np.random.default_rng(seed)
    indices = generator.integers(0, data.size, size=(resamples, data.size))
    means = data[indices].mean(axis=1)
    low, high = np.percentile(means, PERCENTILES)
    return float(low), float(high)


def confusion(results: Sequence[StateResult]) -> Mapping[tuple[str, str], int]:
    """Counts of (expected letter, predicted letter), with ``FAILED`` as a prediction."""
    counts: dict[tuple[str, str], int] = {}
    for result in results:
        for index, face in enumerate(FACES):
            expected = _expected_face(result, index)
            got = result.predicted.get(face)
            for position, expected_letter in enumerate(expected):
                if got is None or position >= len(got):
                    predicted_letter = FAILED
                else:
                    predicted_letter = got[position]
                key = (expected_letter, predicted_letter)
                counts[key] = counts.get(key, 0) + 1
    return counts


def worst_faces(results: Sequence[StateResult], limit: int = 20) -> list[FaceFailure]:
    """Faces scoring below 9/9, lowest first, then by state id."""
    failures: list[FaceFailure] = []
    for result in results:
        for index, face in enumerate(FACES):
            expected = _expected_face(result, index)
            got = result.predicted.get(face)
            if got is None:
                failures.append(FaceFailure(result.state_id, face, 0, "", expected))
                continue
            correct = sum(a == b for a, b in zip(got, expected))
            if correct < STICKERS_PER_FACE:
                failures.append(
                    FaceFailure(result.state_id, face, correct, got, expected)
                )

    failures.sort(key=lambda failure: (failure.correct, failure.state_id, failure.face))
    return failures[:limit]
