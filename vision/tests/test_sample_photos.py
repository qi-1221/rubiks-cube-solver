"""End-to-end check on the sample photos shipped with the repo."""

from __future__ import annotations

import pytest
from PIL import Image

from vision import config
from vision.capture import assemble_state, capture_face
from vision.solve import validate_and_solve, verify_solution

SAMPLE_DIR = config.DATA_DIR / "sample"

#: Label of ``s001`` in ``data/labels.csv``, the cube in the sample photos.
EXPECTED = "UURBULURUFBDBRLFFRLULLFRFFDDURDDLDRUBDBDLULFLBBRDBRFFB"


def test_sample_photos_are_read_and_solved():
    captures = {
        face: capture_face((SAMPLE_DIR / config.PHOTO_NAME[face]).read_bytes(), face)
        for face in config.FACES
    }

    state = assemble_state(captures)

    assert state == EXPECTED
    assert verify_solution(state, validate_and_solve(state))


@pytest.mark.parametrize("face", config.FACES)
def test_sample_photos_carry_no_metadata(face: str):
    """Phone photos hold GPS coordinates, which must not be published."""
    with Image.open(SAMPLE_DIR / config.PHOTO_NAME[face]) as image:
        assert not image.getexif()
