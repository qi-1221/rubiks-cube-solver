"""Pure evaluation metrics for vision predictions.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from vision import config

STICKERS_PER_FACE: int = 9
STICKERS_PER_STATE: int = len(config.FACES) * STICKERS_PER_FACE

__all__ = (
    "STICKERS_PER_FACE",
    "STICKERS_PER_STATE",
    "EvaluationSummary",
    "StateMetrics",
    "compare_state",
    "confusion_matrix",
    "face_accuracy",
    "letter_counts",
    "state_match",
    "sticker_accuracy",
    "summarise",
    "validate_state",
)


@dataclass(frozen=True)
class StateMetrics:
    """Metrics for one predicted cube state."""

    state_id: str
    predicted: str
    expected: str
    exact: bool
    sticker_accuracy: float
    face_accuracy: float
    valid_prediction: bool


@dataclass(frozen=True)
class EvaluationSummary:
    """Aggregate metrics across a set of states."""

    exact_state_accuracy: float
    mean_face_accuracy: float
    confusion: dict[str, dict[str, int]]


def _check_state_length(state: str, name: str) -> None:
    """Reject state strings that are not the full 54 facelets."""
    if len(state) != STICKERS_PER_STATE:
        raise ValueError(f"{name} must be {STICKERS_PER_STATE} characters, got {len(state)}")


def validate_state(state: str) -> bool:
    """Return True when *state* has nine of each face letter."""
    return Counter(state) == {face: 9 for face in config.FACES}


def state_match(predicted: str, expected: str) -> bool:
    """Return True when the two 54-character strings match."""
    return predicted == expected


def sticker_accuracy(predicted: str, expected: str) -> float:
    """Return the fraction of correct facelets."""
    _check_state_length(predicted, "predicted")
    _check_state_length(expected, "expected")
    return sum(pred == exp for pred, exp in zip(predicted, expected)) / STICKERS_PER_STATE


def face_accuracy(predicted: str, expected: str) -> float:
    """Return the fraction of faces whose nine facelets are all correct."""
    _check_state_length(predicted, "predicted")
    _check_state_length(expected, "expected")
    correct_faces = sum(
        predicted[i : i + STICKERS_PER_FACE] == expected[i : i + STICKERS_PER_FACE]
        for i in range(0, STICKERS_PER_STATE, STICKERS_PER_FACE)
    )
    return correct_faces / len(config.FACES)


def letter_counts(state: str) -> dict[str, int]:
    """Count how many times each face letter appears in *state*."""
    counts = Counter(state)
    return {face: counts[face] for face in config.FACES}


def confusion_matrix(
    predicted_states: Sequence[str], expected_states: Sequence[str]
) -> dict[str, dict[str, int]]:
    """Count expected letter against predicted letter.

    The outer key is the expected letter and the inner key is the predicted
    letter.
    """
    confusion: dict[str, dict[str, int]] = {
        face: {face2: 0 for face2 in config.FACES} for face in config.FACES
    }
    if len(predicted_states) != len(expected_states):
        raise ValueError("predicted_states and expected_states must have the same length")
    for index, (predicted, expected) in enumerate(zip(predicted_states, expected_states)):
        _check_state_length(predicted, f"predicted_states[{index}]")
        _check_state_length(expected, f"expected_states[{index}]")
        for pred_letter, exp_letter in zip(predicted, expected):
            if exp_letter not in confusion or pred_letter not in confusion[exp_letter]:
                raise ValueError(
                    f"invalid face letter in state pair {index}: "
                    f"expected {exp_letter!r}, predicted {pred_letter!r}"
                )
            confusion[exp_letter][pred_letter] += 1
    return confusion


def compare_state(
    state_id: str,
    predicted: str,
    expected: str,
    *,
    valid_prediction: bool = False,
) -> StateMetrics:
    """Build the metric record for one state."""
    return StateMetrics(
        state_id=state_id,
        predicted=predicted,
        expected=expected,
        exact=state_match(predicted, expected),
        sticker_accuracy=sticker_accuracy(predicted, expected),
        face_accuracy=face_accuracy(predicted, expected),
        valid_prediction=valid_prediction,
    )


def summarise(results: Sequence[StateMetrics]) -> EvaluationSummary:
    """Aggregate per-state metrics into one summary."""
    if not results:
        raise ValueError("results must contain at least one state")
    exact_state_accuracy = sum(result.exact for result in results) / len(results)
    mean_face_accuracy = sum(result.face_accuracy for result in results) / len(results)
    confusion = confusion_matrix(
        [result.predicted for result in results],
        [result.expected for result in results],
    )
    return EvaluationSummary(
        exact_state_accuracy=exact_state_accuracy,
        mean_face_accuracy=mean_face_accuracy,
        confusion=confusion,
    )