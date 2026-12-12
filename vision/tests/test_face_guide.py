"""Tests for the capture guide shown by the app."""

from __future__ import annotations

import numpy as np
import pytest

from vision import config

#: Outward normal of each face: x points right, y up, z toward the viewer of F.
NORMALS: dict[str, tuple[int, int, int]] = {
    "U": (0, 1, 0),
    "R": (1, 0, 0),
    "F": (0, 0, 1),
    "D": (0, -1, 0),
    "L": (-1, 0, 0),
    "B": (0, 0, -1),
}


@pytest.mark.parametrize("face", config.FACES)
def test_face_guide_matches_cube_geometry(face: str):
    """With a face toward the camera, right is the cross product of up and it."""
    guide = {side: np.array(NORMALS[name]) for side, name in config.FACE_GUIDE[face].items()}

    np.testing.assert_array_equal(guide["right"], np.cross(guide["above"], NORMALS[face]))
    np.testing.assert_array_equal(guide["left"], -guide["right"])
    np.testing.assert_array_equal(guide["below"], -guide["above"])
