"""Tests for the dataset configuration.

These are the only dataset tests that pass before any logic exists, so they
have one job: pin the numbers and shapes that every script derives from
``config``. A change to the plan arithmetic should fail here, not silently
produce a different split in ``plan.csv``.
"""

import pytest

from cube_solver import config
from cube_solver.cube import FACES


def test_photo_filenames_follow_the_capture_order():
    expected = tuple(f"{position}_{face}.jpg" for position, face in enumerate(FACES, start=1))
    assert config.PHOTO_FILENAMES == expected
    assert config.PHOTOS_PER_STATE == len(FACES)


def test_the_plan_adds_up():
    standard = config.STATES_PER_LIGHTING * len(config.STANDARD_LIGHTINGS)
    assert standard + config.STRESS_STATES == config.ACTIVE_STATES
    assert config.ACTIVE_STATES + config.SPARE_STATES == config.PLAN_SIZE


def test_every_standard_state_is_split_into_train_or_test():
    per_lighting = config.TRAIN_PER_LIGHTING + config.TEST_PER_LIGHTING
    assert per_lighting == config.STATES_PER_LIGHTING


def test_the_learning_curve_fits_the_training_split():
    train_states = config.TRAIN_PER_LIGHTING * len(config.STANDARD_LIGHTINGS)
    assert max(config.LEARNING_CURVE_SIZES) <= train_states
    assert tuple(sorted(config.LEARNING_CURVE_SIZES)) == config.LEARNING_CURVE_SIZES


def test_glare_is_held_out_of_the_standard_lightings():
    assert config.Lighting.STRESS_GLARE not in config.STANDARD_LIGHTINGS
    assert config.Lighting.STRESS_GLARE in config.ALL_LIGHTINGS


def test_the_colour_scheme_covers_every_face():
    assert set(config.COLOUR_NAME) == set(FACES)
    assert set(config.COLOUR_RGB) == set(config.COLOUR_NAME.values())


def test_schemas_have_unique_columns():
    for columns in (config.PLAN_COLUMNS, config.LABEL_COLUMNS, config.PATCH_COLUMNS):
        assert len(columns) == len(set(columns))


def test_the_label_schema_carries_the_audit_columns():
    """The QA and integrity columns exist, so they cannot be added retroactively."""
    for column in (
        "facelet_string",
        "scramble",
        "scramble_source",
        "status",
        "captured_at",
        "photo_sha",
        "undo_check",
        "solveback",
        "rotation_ok",
    ):
        assert column in config.LABEL_COLUMNS


def test_enum_values_are_csv_safe():
    enums = (
        config.Split,
        config.Lighting,
        config.Status,
        config.CheckResult,
        config.ScrambleSource,
    )
    for enum in enums:
        for member in enum:
            assert member.value == member.value.lower()
            assert "," not in member.value


def test_state_id_example_has_the_declared_width():
    assert config.STATE_ID_EXAMPLE.startswith(config.STATE_ID_PREFIX)
    assert config.STATE_ID_EXAMPLE[1:].isdigit()
    assert len(config.STATE_ID_EXAMPLE) == 1 + config.STATE_ID_WIDTH


# ---------------------------------------------------------------------------
# Helpers. These are the parts of config you fill in; they are skipped, not
# failing, so the suite stays green while the rest of the pipeline is built.
# ---------------------------------------------------------------------------

PENDING = pytest.mark.skip(reason="config helpers not implemented yet")


@PENDING
def test_state_ids_are_three_digits_and_sortable():
    ids = [config.format_state_id(n) for n in range(1, config.PLAN_SIZE + 1)]
    assert len(set(ids)) == len(ids)
    assert ids == sorted(ids)
    assert ids[0] == config.STATE_ID_EXAMPLE


@PENDING
def test_state_id_round_trips():
    for number in (1, 42, config.PLAN_SIZE):
        assert config.parse_state_id(config.format_state_id(number)) == number


@PENDING
def test_state_id_rejects_a_malformed_value():
    for bad in ("7", "s7", "s0001", "x001", ""):
        with pytest.raises(ValueError):
            config.parse_state_id(bad)


@PENDING
def test_state_id_accepts_the_declared_shape():
    assert config.is_state_id(config.STATE_ID_EXAMPLE)
    assert not config.is_state_id("s1")


@PENDING
def test_paths_helpers_point_inside_the_data_directory():
    state_id = config.STATE_ID_EXAMPLE
    assert config.raw_dir(state_id).parent == config.RAW_DIR
    assert config.inbox_dir(state_id).parent == config.INBOX_DIR
    assert config.qa_dir(state_id).parent == config.QA_DIR
    assert config.net_path(state_id).name == config.NET_FILENAME
    assert [path.name for path in config.photo_paths(state_id)] == list(config.PHOTO_FILENAMES)


@PENDING
def test_rgb_for_face_maps_letters_to_the_scheme():
    assert config.rgb_for_face("U") == config.COLOUR_RGB[config.COLOUR_NAME["U"]]
    with pytest.raises(KeyError):
        config.rgb_for_face("X")
