"""Validate a 54-character cube state and solve it with Kociemba's algorithm."""

from __future__ import annotations

import kociemba

from cube_solver.cube import CENTERS, FACES, SOLVED, apply_moves

__all__ = (
    "StateError",
    "validate_and_solve",
    "validate_state",
    "verify_solution",
)


class StateError(ValueError):
    """A cube state that is malformed or not physically solvable."""


def validate_state(state: str) -> list[str]:
    """Return every problem with a cube state; an empty list means valid."""
    problems: list[str] = []
    if len(state) != 54:
        problems.append(f"state has {len(state)} stickers, expected 54")
    unknown = sorted(set(state) - set(FACES))
    if unknown:
        problems.append(f"unknown stickers: {', '.join(unknown)}")
    wrong_counts = [
        f"{face}={state.count(face)}" for face in FACES if state.count(face) != 9
    ]
    if wrong_counts:
        problems.append("sticker counts off: " + ", ".join(wrong_counts))
    if len(state) == 54:
        wrong_centres = [
            f"{face} centre is {state[index]}"
            for face, index in zip(FACES, CENTERS, strict=True)
            if state[index] != face
        ]
        if wrong_centres:
            problems.append("centres out of order: " + ", ".join(wrong_centres))
    return problems


def validate_and_solve(state: str) -> str:
    """Validate *state*, then return a Kociemba solution in move notation."""
    problems = validate_state(state)
    if problems:
        raise StateError("; ".join(problems))
    try:
        return kociemba.solve(state)
    except ValueError as exc:
        raise StateError(f"not physically solvable: {exc}") from exc


def verify_solution(state: str, solution: str) -> bool:
    """True when *solution* applied to *state* reaches the solved cube."""
    try:
        return apply_moves(state, solution) == SOLVED
    except ValueError:
        return False
