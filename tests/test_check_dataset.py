"""Acceptance criteria for ``cube_solver.dataset.check_dataset``.

Two kinds of test here, and they answer different questions:

* the **sampling** tests prove the geometry works on synthetic faces where the
  answer is known, so a later real-photo failure is a real failure rather than
  a broken crop;
* the **legality** tests prove an impossible cube is named, without asking the
  solver, because "10 red stickers" is a capture error and a solver exception
  is a bad message.

``--fix`` gets its own tests because it is the one place that writes back to
``labels.csv``, and it must never be able to change a label.

    uv sync --extra dataset
    uv run pytest -q tests/test_check_dataset.py
"""

import pytest

pytestmark = pytest.mark.skip(reason="check_dataset not implemented yet")


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------


def test_face_bbox_finds_a_square_on_a_plain_background():
    """Draw a 300x300 square on a grey canvas and assert the box is within a few
    pixels of where it was drawn."""


def test_face_bbox_raises_when_there_is_no_face():
    """A plain canvas must not return an arbitrary box."""


def test_sample_face_returns_nine_lab_triplets():
    """A face of nine known colours returns them in row-major order, and the
    centre triplet is closest to the centre colour."""


def test_sample_face_is_robust_to_a_specular_highlight():
    """Paint one cell with a blown-out highlight: the median is still the
    sticker colour, and the glare fraction is high for that cell only."""


def test_face_centres_use_the_middle_cell():
    """Changing a corner cell must not change the reference palette."""


# ---------------------------------------------------------------------------
# Rotation
# ---------------------------------------------------------------------------


def test_best_rotation_is_zero_for_an_exact_match():
    """Returns rotation 0 and correct == 9."""


@pytest.mark.parametrize("turns", [1, 2, 3])
def test_best_rotation_recovers_a_turned_face(turns):
    """A face rotated by 90*turns degrees reports offset 90*turns and 9/9
    correct, which is what distinguishes "turned photo" from "glare"."""


def test_best_rotation_of_a_wrong_face_scores_low():
    """A completely different face must not find a rotation that explains it."""


# ---------------------------------------------------------------------------
# Legality
# ---------------------------------------------------------------------------


def test_state_problems_accepts_the_solved_cube():
    """Returns an empty list."""


def test_state_problems_accepts_a_scrambled_state():
    """apply_moves(SOLVED, "R U R' U'") is legal but not solved: no problems."""


def test_state_problems_flags_ten_of_one_colour():
    """The message names the colour and the count."""


def test_state_problems_flags_a_wrong_centre():
    """A state whose U centre is R is impossible on a legal cube; this must be
    caught before the solver raises its unhelpful message."""


def test_state_problems_flags_a_single_corner_twist():
    """A legal state with one corner twisted is not solvable; the message says
    twist rather than parity."""


def test_state_problems_flags_an_odd_permutation():
    """Swapping two stickers changes parity and must be reported as such."""


# ---------------------------------------------------------------------------
# Reports and fixes
# ---------------------------------------------------------------------------


def test_report_agreement_counts_all_fifty_four_cells():
    """Six faces of nine cells, so a single wrong sticker is 53/54."""


def test_format_report_names_the_failing_cell():
    """The message says which face, which cell, what was read and what was
    expected, because that is what you need to fix the shot."""


def test_fix_never_changes_the_facelet_string():
    """The label is ground truth and the photos are evidence; this is the one
    invariant the whole dataset rests on."""


def test_fix_marks_a_clean_state_verified():
    """rotation_ok, n_photos and photo_sha are written and status becomes
    verified."""


def test_fix_sends_a_low_agreement_state_to_needs_review():
    """It records the measured facts but does not verify."""


def test_check_all_reports_duplicate_labels():
    """Two states with the same facelet_string are flagged."""


def test_check_all_reports_duplicate_scrambles():
    """A pasted twice scramble is flagged even when the states differ."""


def test_check_all_reports_states_close_to_solved():
    """With --min-moves, a four-move state is mentioned but not rejected."""
