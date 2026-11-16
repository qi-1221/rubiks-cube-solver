"""Acceptance criteria for ``cube_solver.dataset.plan_dataset``.

The plan is frozen and its split is published, so these tests are mostly about
refusing to change it: the allocation must be exactly the one ``config``
declares, and a second run must not quietly overwrite a committed file.

    uv run pytest -q tests/test_plan_dataset.py
"""

import pytest

pytestmark = pytest.mark.skip(reason="plan_dataset not implemented yet")


def test_plan_rows_have_exactly_the_declared_columns():
    """Keys equal config.PLAN_COLUMNS, in that order, and no extras."""


def test_state_ids_are_sequential_and_complete():
    """s001..s060, no gaps, in ascending order."""


def test_each_standard_lighting_has_nine_train_and_three_test():
    """The allocation per lighting equals config.TRAIN_PER_LIGHTING and
    config.TEST_PER_LIGHTING, and no state is both."""


def test_stress_rows_use_the_glare_lighting():
    """Every split=stress row has lighting=stress_glare, and no standard
    lighting row has it."""


def test_spare_rows_are_never_train_or_test():
    """split=spare for exactly config.SPARE_STATES rows, so a spare can never
    be trained on by accident."""


def test_shoot_order_is_one_based_within_each_block():
    """Each lighting's shoot_order runs 1..n with no repeats, so a session can
    be shot in the printed order."""


def test_the_same_seed_gives_the_same_plan():
    """build_plan(seed=7) is equal twice; seed=None is allowed to differ."""


def test_write_plan_refuses_to_overwrite_an_existing_file():
    """Returns a non-zero exit code and leaves the file byte-identical."""


def test_write_plan_force_overwrites():
    """With force the file is replaced and the row count is unchanged."""


def test_read_plan_rejects_a_gapped_id_sequence():
    """Deleting a row must be detected, not silently accepted."""
