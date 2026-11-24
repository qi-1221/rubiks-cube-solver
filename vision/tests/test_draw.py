"""Tests for the drawing helpers used by the app."""

from __future__ import annotations

import numpy as np
import pytest

from vision import config
from vision.draw import labels_image


def test_labels_image_fills_one_swatch_per_label():
    image = labels_image("U" * 9, cell_size=9, gap=0)

    assert image.shape == (27, 27, 3)
    np.testing.assert_array_equal(
        image, np.full((27, 27, 3), config.COLOUR_ANCHOR_RGB["white"][::-1], dtype=np.uint8)
    )


def test_labels_image_places_labels_in_row_major_order():
    image = labels_image("UUUUUUUUR", cell_size=9, gap=0)

    np.testing.assert_array_equal(
        image[22, 22], np.array(config.COLOUR_ANCHOR_RGB["red"][::-1], dtype=np.uint8)
    )
    np.testing.assert_array_equal(
        image[4, 4], np.array(config.COLOUR_ANCHOR_RGB["white"][::-1], dtype=np.uint8)
    )


def test_labels_image_draws_a_divider_between_cells():
    image = labels_image("U" * 9, cell_size=9, gap=2)

    assert (image[8, 4] == 0).all()
    assert (image[4, 8] == 0).all()
    assert (image[3, 4] != 0).all()


def test_labels_image_rejects_a_short_face():
    with pytest.raises(ValueError, match="expected 9 labels"):
        labels_image("UUUUUUUU")


def test_labels_image_rejects_an_unknown_label():
    with pytest.raises(ValueError, match="unknown face label"):
        labels_image("UUUUUUUUX")
