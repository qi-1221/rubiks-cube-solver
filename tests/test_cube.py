"""Tests for the virtual cube in src/cube_solver/cube.py.
"""

import random

import kociemba
import pytest

from cube_solver.cube import (
    CENTERS,
    FACES,
    MOVES,
    SOLVED,
    apply_moves,
    apply_perm,
    compose_perms,
    cycles_to_perm,
    invert_moves,
    invert_perm,
    is_solved,
    is_valid_perm,
    random_scramble,
    separate_moves,
)

#: Facelets each quarter turn must permute. Hardcoded so a wrong index in a
#: cycle reports as "wrong layer", not as an obscure solver failure.
LAYER_INDICES = {
    "U": {0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 18, 19, 20, 36, 37, 38, 45, 46, 47},
    "R": {2, 5, 8, 9, 10, 11, 12, 14, 15, 16, 17, 20, 23, 26, 29, 32, 35, 45, 48, 51},
    "F": {6, 7, 8, 9, 12, 15, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 29, 38, 41, 44},
    "D": {15, 16, 17, 24, 25, 26, 27, 28, 29, 30, 32, 33, 34, 35, 42, 43, 44, 51, 52, 53},
    "L": {0, 3, 6, 18, 21, 24, 27, 30, 33, 36, 37, 38, 39, 41, 42, 43, 44, 47, 50, 53},
    "B": {0, 1, 2, 11, 14, 17, 33, 34, 35, 36, 39, 42, 45, 46, 47, 48, 50, 51, 52, 53},
}

#: A legal but scrambled state from outside this project (Kociemba's docs).
#: Nothing here generated it, so it cannot be "solved" by cancelling an error.
EXTERNAL_STATE = "DRLUUBFBRBLURRLRUBLRDDFDLFUFUFFDBRDUBRUFLLFDDBFLUBLRBD"

#: Frozen (scramble, resulting state) pairs. Generated once from a verified
#: implementation; they pin the absolute encoding so a consistently renumbered
#: layout, or a re-derived but different table, fails loudly.
GOLDEN_STATES = [
    ("R U R' U'", "UULUUFUUFRRUBRRURRFFDFFUFFFDDRDDDDDDBLLLLLLLLBRRBBBBBB"),
    ("F R U R' U' F'", "UULUUFUBLUUURRRRRRRUFFFFFFFDDDDDDDDDBLFLLLLLLBRRBBBBBB"),
    ("R2 D2 L2 U B'", "LLBUUUDDDFBURRULLURRRBFBBBBUDDUDDLRFUFBDLLDLLRFFRBFRFF"),
]

@pytest.mark.parametrize("face", FACES)
def test_move_is_a_valid_permutation(face):
    assert is_valid_perm(MOVES[face])


@pytest.mark.parametrize("face", FACES)
def test_centers_never_move(face):
    perm = MOVES[face]
    assert all(perm[centre] == centre for centre in CENTERS)


@pytest.mark.parametrize("face", FACES)
def test_exactly_twenty_stickers_move(face):
    assert sum(1 for i, source in enumerate(MOVES[face]) if i != source) == 20


@pytest.mark.parametrize("face", FACES)
def test_move_touches_only_its_own_layer(face):
    moved = {i for i, source in enumerate(MOVES[face]) if i != source}
    assert moved == LAYER_INDICES[face]


def test_all_six_base_moves_are_distinct():
    assert len({MOVES[face] for face in FACES}) == len(FACES)


@pytest.mark.parametrize("face", FACES)
def test_four_quarter_turns_return_to_start(face):
    assert apply_moves(SOLVED, " ".join([face] * 4)) == SOLVED


@pytest.mark.parametrize("face", FACES)
def test_move_then_inverse_returns_to_start(face):
    assert apply_moves(SOLVED, f"{face} {face}'") == SOLVED


@pytest.mark.parametrize("face", FACES)
def test_double_move_equals_two_quarters(face):
    assert apply_moves(SOLVED, f"{face}2") == apply_moves(SOLVED, " ".join([face] * 2))


def test_invert_perm_is_the_inverse():
    identity = tuple(range(54))
    for face in FACES:
        assert compose_perms(MOVES[face], invert_perm(MOVES[face])) == identity


def test_compose_perms_applies_first_then_second():
    """Guards the documented order; compose(first, second) == first, then second."""
    for state in (SOLVED, EXTERNAL_STATE, apply_moves(SOLVED, "R U B'")):
        for first, second in [("R", "U"), ("U", "R"), ("F2", "L'"), ("D", "B2")]:
            expected = apply_perm(apply_perm(state, MOVES[first]), MOVES[second])
            assert apply_perm(state, compose_perms(MOVES[first], MOVES[second])) == expected


def test_sexy_move_has_order_six():
    state = SOLVED
    for _ in range(5):
        state = apply_moves(state, "R U R' U'")
        assert not is_solved(state)
    assert is_solved(apply_moves(state, "R U R' U'"))


def test_inverse_moves_undo_a_scramble():
    scramble = "R U2 F' D L2 B R' U"
    scrambled = apply_moves(SOLVED, scramble)
    assert not is_solved(scrambled)
    assert apply_moves(scrambled, invert_moves(scramble)) == SOLVED


@pytest.mark.parametrize("face", FACES)
def test_solver_returns_exactly_the_inverse_of_each_move(face):
    scrambled = apply_moves(SOLVED, face)
    solution = kociemba.solve(scrambled)
    assert solution == face + "'"
    assert apply_moves(scrambled, solution) == SOLVED


def test_external_state_is_solved_by_solver():
    assert apply_moves(EXTERNAL_STATE, kociemba.solve(EXTERNAL_STATE)) == SOLVED


def test_solver_rejects_an_illegal_cube():
    """Ten U stickers is not a cube; the solver must refuse rather than answer."""
    illegal = "U" * 10 + "R" * 8 + "F" * 9 + "D" * 9 + "L" * 9 + "B" * 9
    with pytest.raises(ValueError):
        kociemba.solve(illegal)


@pytest.mark.parametrize("scramble,expected", GOLDEN_STATES)
def test_golden_states_are_unchanged(scramble, expected):
    assert apply_moves(SOLVED, scramble) == expected


@pytest.mark.parametrize("seed", range(50))
def test_random_scrambles_are_solved_by_solver(seed):
    rng = random.Random(seed)
    scramble = random_scramble(20, rng=rng)
    scrambled = apply_moves(SOLVED, scramble)
    assert not is_solved(scrambled)
    solution = kociemba.solve(scrambled)
    assert apply_moves(scrambled, solution) == SOLVED, f"seed={seed} scramble={scramble}"


def test_random_scramble_is_reproducible_for_a_seed():
    assert random_scramble(20, rng=random.Random(7)) == random_scramble(20, rng=random.Random(7))


def test_random_scramble_never_repeats_a_face():
    tokens = separate_moves(random_scramble(50, rng=random.Random(1)))
    assert all(a[0] != b[0] for a, b in zip(tokens, tokens[1:]))


def test_state_of_wrong_length_is_rejected():
    with pytest.raises(ValueError, match="54 characters"):
        apply_moves(SOLVED[:-1], "U")


def test_unknown_move_is_rejected():
    with pytest.raises(ValueError, match="invalid move"):
        apply_moves(SOLVED, "X")


def test_overlapping_cycles_are_rejected():
    with pytest.raises(ValueError, match="more than one cycle"):
        cycles_to_perm([(0, 1, 2, 3), (3, 4, 5, 6)])
