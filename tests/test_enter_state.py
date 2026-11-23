"""Recording a state before shooting, and the two physical checks after it."""

import pytest

from cube_solver import config, cube, dataio
from cube_solver.config import CheckResult, LABEL_COLUMNS, ScrambleSource
from cube_solver.dataset import enter_state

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


def test_record_pending_writes_a_label_row(tmp_path):
    labels = tmp_path / "labels.csv"
    assert (
        enter_state.record_pending(
            "s001",
            scramble=SCRAMBLE,
            state=STATE,
            source=ScrambleSource.CSTIMER,
            session_id="2026-11-20-a",
            cube_id="c1",
            lighting="daylight_window",
            labels_path=labels,
        )
        == "inserted"
    )
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert row["facelet_string"] == STATE
    assert row["scramble"] == SCRAMBLE
    assert row["lighting"] == "daylight_window"
    assert row["status"] == config.Status.PENDING_PHOTOS
    assert row["session_id"] == "2026-11-20-a"
    assert row["rotation_ok"] == ""
    assert "split" not in row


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


def test_record_pending_updates_existing_conditions_without_clobbering_photos(tmp_path):
    labels = tmp_path / "labels.csv"
    enter_state.record_pending(
        "s001",
        scramble=SCRAMBLE,
        state=STATE,
        source=ScrambleSource.CSTIMER,
        session_id="s1",
        cube_id="c1",
        lighting="daylight_window",
        labels_path=labels,
    )
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    row["n_photos"] = "6"
    row["photo_sha"] = "abc"
    row["captured_at"] = "2026-01-01T00:00:00+00:00"
    row["status"] = config.Status.INGESTED.value
    dataio.write_rows_atomic(labels, LABEL_COLUMNS, [row])

    result = enter_state.record_pending(
        "s001",
        scramble=SCRAMBLE,
        state=STATE,
        source=ScrambleSource.CSTIMER,
        session_id="s2",
        cube_id="c1",
        lighting="warm_lamp",
        camera="phone",
        labels_path=labels,
    )
    assert result == "updated"
    updated = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert updated["lighting"] == "warm_lamp"
    assert updated["session_id"] == "s2"
    assert updated["camera"] == "phone"
    assert updated["n_photos"] == "6"
    assert updated["photo_sha"] == "abc"
    assert updated["captured_at"] == "2026-01-01T00:00:00+00:00"
    assert updated["status"] == config.Status.INGESTED


def test_record_pending_refuses_a_different_scramble_for_existing_state(tmp_path):
    labels = tmp_path / "labels.csv"
    enter_state.record_pending(
        "s001",
        scramble=SCRAMBLE,
        state=STATE,
        source=ScrambleSource.CSTIMER,
        session_id="s",
        cube_id="c1",
        labels_path=labels,
    )
    with pytest.raises(ValueError, match="different facelet_string|different scramble"):
        enter_state.record_pending(
            "s001",
            scramble="R U R' U2 F",
            state=cube.apply_moves(cube.SOLVED, "R U R' U2 F"),
            source=ScrambleSource.CSTIMER,
            session_id="s",
            cube_id="c1",
            labels_path=labels,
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


def test_cli_records_lighting(tmp_path):
    labels = tmp_path / "labels.csv"
    args = enter_state.parse_args(
        [
            "s001",
            "--scramble",
            SCRAMBLE,
            "--source",
            "cstimer",
            "--lighting",
            "warm lamp",
            "--labels-path",
            str(labels),
        ]
    )
    assert enter_state.run(args) == 0
    row = dataio.read_rows(labels, LABEL_COLUMNS)[0]
    assert row["lighting"] == "warm lamp"
