"""Virtual 3x3 Rubik's cube as a 54-character facelet string.

State format (Kociemba order): U R F D L B, nine stickers per face.

    indices   0-8   U face
              9-17  R face
              18-26 F face
              27-35 D face
              36-44 L face
              45-53 B face

Permutation convention (gather), used everywhere in this file:

    new_state[i] = old_state[perm[i]]

so ``perm[i]`` is the position the sticker now at ``i`` came from.

Cycle convention for :func:`cycles_to_perm`: the cycle ``(a, b, c, d)`` means
the sticker at ``a`` moves to ``b``, ``b`` moves to ``c``, ``c`` moves to ``d``
and ``d`` moves back to ``a``.
"""

import random
from types import MappingProxyType
from typing import Mapping, Sequence

Perm = tuple[int, ...]
State = str

STATE_LENGTH = 54
FACES: tuple[str, ...] = ("U", "R", "F", "D", "L", "B")
SOLVED: State = "".join(face * 9 for face in FACES)

FACE_OFFSET: Mapping[str, int] = MappingProxyType(
    {face: 9 * i for i, face in enumerate(FACES)}
)

#: Facelet index of each face centre. Centres never move.
CENTERS: tuple[int, ...] = tuple(FACE_OFFSET[face] + 4 for face in FACES)

#: The 20 facelets each quarter turn permutes, as disjoint cycles.
#: Face rotates first, then the four adjacent columns/rows.
#: Verified against an independent (position, normal) model of the cube and
#: against the solver; see tests/test_cube.py.
BASE_CYCLES: Mapping[str, tuple[tuple[int, ...], ...]] = MappingProxyType(
    {
        "U": ((0, 2, 8, 6), (1, 5, 7, 3), (9, 18, 36, 45), (10, 19, 37, 46), (11, 20, 38, 47)),
        "R": ((9, 11, 17, 15), (10, 14, 16, 12), (2, 51, 29, 20), (5, 48, 32, 23), (8, 45, 35, 26)),
        "F": ((18, 20, 26, 24), (19, 23, 25, 21), (6, 9, 29, 44), (7, 12, 28, 41), (8, 15, 27, 38)),
        "D": ((27, 29, 35, 33), (28, 32, 34, 30), (24, 15, 51, 42), (25, 16, 52, 43), (26, 17, 53, 44)),
        "L": ((36, 38, 44, 42), (37, 41, 43, 39), (0, 18, 27, 53), (3, 21, 30, 50), (6, 24, 33, 47)),
        "B": ((45, 47, 53, 51), (46, 50, 52, 48), (2, 36, 33, 17), (1, 39, 34, 14), (0, 42, 35, 11)),
    }
)


def cycles_to_perm(cycles: Sequence[Sequence[int]]) -> Perm:
    """Convert disjoint cycles into a gather permutation.

    Every index may appear in at most one cycle; an overlap would be silently
    half-applied, so it is rejected instead.
    """
    perm = list(range(STATE_LENGTH))
    seen: set[int] = set()
    for cycle in cycles:
        for index in cycle:
            if not 0 <= index < STATE_LENGTH:
                raise ValueError(f"facelet index out of range: {index}")
            if index in seen:
                raise ValueError(f"facelet index {index} appears in more than one cycle")
            seen.add(index)
        size = len(cycle)
        for i in range(size):
            perm[cycle[(i + 1) % size]] = cycle[i]
    return tuple(perm)


def invert_perm(perm: Perm) -> Perm:
    """Inverse of a gather permutation."""
    inverse = [0] * len(perm)
    for index, source in enumerate(perm):
        inverse[source] = index
    return tuple(inverse)


def is_valid_perm(perm: Perm) -> bool:
    """True if ``perm`` is a permutation of the 54 facelet indices."""
    return len(perm) == STATE_LENGTH and set(perm) == set(range(STATE_LENGTH))


def compose_perms(first: Perm, second: Perm) -> Perm:
    """Compose two permutations: apply ``first`` and then ``second``.

    Note the order: it is (first, then second), not the mathematical ``f o g``
    reading where the right-hand argument is applied first.
    """
    return tuple(first[second[i]] for i in range(len(first)))


def build_all_moves() -> dict[str, Perm]:
    """Build the 18 quarter, prime and double turns from the six base cycles."""
    moves: dict[str, Perm] = {}
    for face, cycles in BASE_CYCLES.items():
        quarter = cycles_to_perm(cycles)
        moves[face] = quarter
        moves[face + "'"] = invert_perm(quarter)
        moves[face + "2"] = compose_perms(quarter, quarter)
    return moves


#: All 18 move strings mapped to their permutation.
MOVES: Mapping[str, Perm] = MappingProxyType(build_all_moves())

_ALL_MOVES: tuple[str, ...] = tuple(MOVES)
_CANDIDATES: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {face: tuple(m for m in _ALL_MOVES if m[0] != face) for face in FACES + ("",)}
)


def separate_moves(moves: str) -> list[str]:
    """Split a solution into individual moves, validating each one.

    ``"U R' F2"`` becomes ``["U", "R'", "F2"]``.
    """
    tokens = moves.split()
    for token in tokens:
        if token not in MOVES:
            raise ValueError(f"invalid move: {token!r}")
    return tokens


def apply_perm(state: State, perm: Perm) -> State:
    """Apply one permutation to a cube state."""
    if len(state) != STATE_LENGTH:
        raise ValueError(f"state must be {STATE_LENGTH} characters, got {len(state)}")
    return "".join(state[source] for source in perm)


def apply_moves(state: State, moves: str) -> State:
    """Apply a whitespace-separated move sequence to a cube state."""
    for move in separate_moves(moves):
        state = apply_perm(state, MOVES[move])
    return state


def is_solved(state: State) -> bool:
    """True if the state is exactly the solved colouring."""
    return state == SOLVED


def random_scramble(length: int = 20, rng: random.Random | None = None) -> str:
    """Generate a random scramble that never turns the same face twice in a row.

    Pass ``rng`` for reproducible scrambles (``random.Random(seed)``).
    """
    if length < 0:
        raise ValueError(f"length must be non-negative, got {length}")
    rng = rng if rng is not None else random.Random()
    scramble: list[str] = []
    last_face = ""
    for _ in range(length):
        move = rng.choice(_CANDIDATES[last_face])
        scramble.append(move)
        last_face = move[0]
    return " ".join(scramble)


def invert_moves(moves: str) -> str:
    """Invert a move sequence: reverse the order and invert each turn."""
    inverted: list[str] = []
    for move in reversed(separate_moves(moves)):
        if move.endswith("'"):
            inverted.append(move[0])
        elif move.endswith("2"):
            inverted.append(move)
        else:
            inverted.append(move + "'")
    return " ".join(inverted)


__all__ = [
    "BASE_CYCLES",
    "CENTERS",
    "FACES",
    "FACE_OFFSET",
    "MOVES",
    "Perm",
    "SOLVED",
    "STATE_LENGTH",
    "State",
    "apply_moves",
    "apply_perm",
    "build_all_moves",
    "compose_perms",
    "cycles_to_perm",
    "invert_moves",
    "invert_perm",
    "is_solved",
    "is_valid_perm",
    "random_scramble",
    "separate_moves",
]
