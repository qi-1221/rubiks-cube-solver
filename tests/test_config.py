"""Tests for the dataset configuration.

These tests pin the numbers and shapes that every script derives from
``config``.
"""

import pytest

from cube_solver import config
from cube_solver.cube import FACES


def test_photo_filenames_follow_the_capture_order():
    expected = tuple(f"{position}_{face}.jpg" for position, face in enumerate(FACES, start=1))
    assert config.PHOTO_FILENAMES == expected
    assert config.PHOTOS_PER_STATE == len(FACES)


def test_the_label_schema_carries_the_upload_columns():
    """Keep the integrity and condition columns in the label schema."""
    for name in (
        "state_id",
        "facelet_string",
        "scramble",
        "lighting",
        "session_id",
        "captured_at",
        "n_photos",
        "photo_sha",
        "status",
        "notes",
    ):
        assert name in config.LABEL_COLUMNS
    assert "split" not in config.LABEL_COLUMNS


def test_every_face_has_a_colour_name():
    assert set(config.COLOUR_NAME) == set(FACES)
    assert len(set(config.COLOUR_NAME.values())) == len(FACES)


def test_a_state_id_round_trips_through_its_helpers():
    assert config.format_state_id(1) == "s001"
    assert config.format_state_id(54) == "s054"
    assert config.parse_state_id("s001") == 1
    assert config.is_state_id("s001")
    assert not config.is_state_id("001")
    assert not config.is_state_id("s1")


@pytest.mark.parametrize("bad", [0, -1, 1.5, True, "1"])
def test_format_state_id_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        config.format_state_id(bad)


@pytest.mark.parametrize("bad", ["", "s1", "s0001", "S001", "s01", "x001"])
def test_parse_state_id_rejects_malformed_values(bad):
    with pytest.raises(ValueError):
        config.parse_state_id(bad)
