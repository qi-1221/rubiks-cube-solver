"""Recording a state before shooting, and the two physical checks after it."""

import pytest

from cube_solver import config, cube, dataio
from cube_solver.config import CheckResult, LABEL_COLUMNS, ScrambleSource
from cube_solver.dataset import enter_state, plan_dataset

SCRAMBLE = "R U R' U'"
STATE = cube.apply_moves(cube.SOLVED, SCRAMBLE)


def test_parse_scramble_accepts_ctimer_formatting():
    assert enter_state.parse_scramble("R U\n R'U2  F") == "R U R' U2 F"


def test_parse_scramble_names_an_invalid_token():
    with pytest.raises(ValueError, match="invalid scramble token"):
        enter_state.parse_scramble("R X U")
    with pytest.raises(ValueError, match="empty"):
        enter_state.parse_scramble("   ")


def test_state_from_scramble_is_the_reference_ground_truth():
    assert enter_state.state_from_scramble(SCRAMBLE) == STATE


def test_summary_shows_the_facelets_without_a_net_prompt():
    text = enter_state.summary("s001", SCRAMBLE, STATE)
    assert "Facelets:" in text
    assert STATE in text
    assert "net" not in text.lower()


def test_record_pending_copies_lighting_and_split_from_the_plan(tmp_path):
    labels = tmp_path / "labels.csv"
    assert (
        enter_state.record_pending(
            "s001",
            scramble=SCRAMBLE,
            state=STATE,
            source=ScrambleSource.CSTIMER,
            session_id="2026-11-20-a",
            cube_id="c1",
            labels_path=labels,
        )
        == "inserted"
    )
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    planned = next(row for row in plan_dataset.read_plan() if row["state_id"] == "s001")
    assert row["facelet_string"] == STATE
    assert row["scramble"] == SCRAMBLE
    assert row["lighting"] == planned["lighting"]
    assert row["split"] == planned["split"]
    assert row["status"] == config.Status.PENDING_PHOTOS
    assert row["session_id"] == "2026-11-20-a"
    assert row["rotation_ok"] == ""


def test_record_pending_rejects_a_state_that_does_not_match_the_scramble(tmp_path):
    with pytest.raises(ValueError, match="apply_moves"):
        enter_state.record_pending(
            "s001",
            scramble=SCRAMBLE,
            state=cube.SOLVED,
            source=ScrambleSource.MANUAL,
            session_id="s",
            cube_id="c1",
            labels_path=tmp_path / "labels.csv",
        )


def test_record_undo_decision_rule(tmp_path):
    labels = tmp_path / "labels.csv"
    enter_state.record_pending(
        "s001",
        scramble=SCRAMBLE,
        state=STATE,
        source=ScrambleSource.GENERATED,
        session_id="s",
        cube_id="c1",
        labels_path=labels,
    )
    enter_state.record_undo(
        "s001",
        undo_check=CheckResult.OK,
        solveback=CheckResult.OK,
        labels_path=labels,
    )
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert row["undo_check"] == "ok"
    assert row["solveback"] == "ok"
    assert row["status"] == config.Status.PENDING_PHOTOS

    enter_state.record_undo(
        "s001",
        undo_check=CheckResult.FAILED,
        solveback=CheckResult.SKIPPED,
        labels_path=labels,
    )
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert row["status"] == config.Status.NEEDS_REVIEW
    assert "reshoot" in row["notes"]


def test_dry_run_writes_no_label(tmp_path):
    labels = tmp_path / "labels.csv"
    args = enter_state.parse_args(
        [
            "s001",
            "--scramble",
            SCRAMBLE,
            "--source",
            "cstimer",
            "--dry-run",
            "--labels-path",
            str(labels),
        ]
    )
    assert enter_state.run(args) == 0
    assert not labels.exists()


def test_a_pasted_scramble_requires_a_source(tmp_path):
    args = enter_state.parse_args(
        ["s001", "--scramble", SCRAMBLE, "--labels-path", str(tmp_path / "labels.csv")]
    )
    assert enter_state.run(args) == 1


def test_record_pending_in_free_mode_uses_declared_conditions(tmp_path):
    labels = tmp_path / "labels.csv"
    assert (
        enter_state.record_pending(
            "s061",
            scramble=SCRAMBLE,
            state=STATE,
            source=ScrambleSource.CSTIMER,
            session_id="2026-11-22-debug",
            cube_id="c1",
            lighting="normal lighting",
            background="yellow",
            plan=False,
            labels_path=labels,
        )
        == "inserted"
    )
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert row["lighting"] == "normal lighting"
    assert row["background"] == "yellow"
    assert row["split"] == ""
    assert row["status"] == config.Status.PENDING_PHOTOS


def test_record_pending_in_free_mode_refuses_an_existing_label(tmp_path):
    labels = tmp_path / "labels.csv"
    options = dict(
        scramble=SCRAMBLE,
        state=STATE,
        source=ScrambleSource.CSTIMER,
        session_id="debug",
        cube_id="c1",
        lighting="normal lighting",
        plan=False,
        labels_path=labels,
    )
    enter_state.record_pending("s061", **options)
    with pytest.raises(ValueError, match="refusing to overwrite"):
        enter_state.record_pending("s061", **options)


def test_free_mode_cli_accepts_declared_conditions(tmp_path):
    labels = tmp_path / "labels.csv"
    args = enter_state.parse_args(
        [
            "s061",
            "--scramble",
            SCRAMBLE,
            "--source",
            "cstimer",
            "--no-plan",
            "--lighting",
            "warm lamp",
            "--background",
            "dark cloth",
            "--session",
            "debug",
            "--labels-path",
            str(labels),
        ]
    )
    assert enter_state.run(args) == 0
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert row["lighting"] == "warm lamp"
    assert row["background"] == "dark cloth"
    assert row["split"] == ""


def test_free_mode_requires_declared_lighting(tmp_path):
    args = enter_state.parse_args(
        [
            "s061",
            "--scramble",
            SCRAMBLE,
            "--source",
            "cstimer",
            "--no-plan",
            "--labels-path",
            str(tmp_path / "labels.csv"),
        ]
    )
    assert enter_state.run(args) == 1
