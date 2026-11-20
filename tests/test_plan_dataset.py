"""Acceptance criteria for ``cube_solver.dataset.plan_dataset``.

The plan is frozen and its split is published, so these tests are mostly about
refusing to change it: the allocation must be exactly the one ``config``
declares, and a second run must not quietly overwrite a committed file.

    uv run pytest -q tests/test_plan_dataset.py
"""

from collections import Counter

import pytest

from cube_solver import config, dataio
from cube_solver.dataset import plan_dataset


def test_plan_rows_have_exactly_the_declared_columns():
    """Keys equal config.PLAN_COLUMNS, in that order, and no extras."""
    rows = plan_dataset.build_plan(seed=7)
    assert all(tuple(row) == config.PLAN_COLUMNS for row in rows)


def test_state_ids_are_sequential_and_complete():
    """s001..s060, no gaps, in ascending order."""
    rows = plan_dataset.build_plan(seed=7)
    assert [row["state_id"] for row in rows] == [
        config.format_state_id(number) for number in range(1, config.PLAN_SIZE + 1)
    ]


def test_each_standard_lighting_has_nine_train_and_three_test():
    """The allocation per lighting equals config.TRAIN_PER_LIGHTING and
    config.TEST_PER_LIGHTING, and no state is both."""
    rows = plan_dataset.build_plan(seed=7)
    for lighting in config.STANDARD_LIGHTINGS:
        subset = [row for row in rows if row["lighting"] == lighting.value]
        counts = Counter(row["split"] for row in subset)
        assert len(subset) == config.STATES_PER_LIGHTING
        assert counts["train"] == config.TRAIN_PER_LIGHTING
        assert counts["test"] == config.TEST_PER_LIGHTING


def test_stress_rows_use_the_glare_lighting():
    """Every split=stress row has lighting=stress_glare, and no standard
    lighting row has it."""
    rows = plan_dataset.build_plan(seed=7)
    stress = [row for row in rows if row["split"] == config.Split.STRESS]
    assert len(stress) == config.STRESS_STATES
    assert {row["lighting"] for row in stress} == {config.Lighting.STRESS_GLARE.value}
    assert all(
        row["lighting"] != config.Lighting.STRESS_GLARE.value
        for row in rows
        if row["split"] in (config.Split.TRAIN, config.Split.TEST)
    )


def test_spare_rows_are_never_train_or_test():
    """split=spare for exactly config.SPARE_STATES rows, so a spare can never
    be trained on by accident."""
    rows = plan_dataset.build_plan(seed=7)
    spare = [row for row in rows if row["split"] == config.Split.SPARE]
    assert len(spare) == config.SPARE_STATES
    assert all(not row["lighting"] for row in spare)


def test_shoot_order_is_one_based_within_each_block():
    """Each lighting's shoot_order runs 1..n with no repeats, so a session can
    be shot in the printed order."""
    rows = plan_dataset.build_plan(seed=7)
    for lighting in (*config.STANDARD_LIGHTINGS, config.Lighting.STRESS_GLARE):
        subset = [row for row in rows if row["lighting"] == lighting.value]
        assert sorted(int(row["shoot_order"]) for row in subset) == list(
            range(1, len(subset) + 1)
        )


def test_the_same_seed_gives_the_same_plan():
    """build_plan(seed=7) is equal twice; seed=None is allowed to differ."""
    assert plan_dataset.build_plan(seed=7) == plan_dataset.build_plan(seed=7)


def test_write_plan_refuses_to_overwrite_an_existing_file(tmp_path):
    """Returns a non-zero exit code and leaves the file byte-identical."""
    path = tmp_path / "plan.csv"
    path.write_bytes(b"already committed\n")
    args = plan_dataset.parse_args(["--plan-path", str(path)])
    assert plan_dataset.run(args) != 0
    assert path.read_bytes() == b"already committed\n"


def test_write_plan_force_overwrites(tmp_path):
    """With force the file is replaced and the row count is unchanged."""
    path = tmp_path / "plan.csv"
    path.write_text("stale", encoding="utf-8")
    args = plan_dataset.parse_args(["--plan-path", str(path), "--force", "--seed", "7"])
    assert plan_dataset.run(args) == 0
    assert len(plan_dataset.read_plan(path)) == config.PLAN_SIZE


def test_read_plan_rejects_a_gapped_id_sequence(tmp_path):
    """Deleting a row must be detected, not silently accepted."""
    path = tmp_path / "plan.csv"
    plan_dataset.write_plan(plan_dataset.build_plan(seed=7), path)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    del lines[5]
    path.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(dataio.DataIOError):
        plan_dataset.read_plan(path)
