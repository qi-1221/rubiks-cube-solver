"""Tests for the k-means sticker classifier."""

from __future__ import annotations

import numpy as np

from vision import classify, config
from vision.pipeline import assemble

PALETTE = {
    "U": np.array([90.0, 10.0, 10.0], dtype=np.float32),
    "R": np.array([60.0, 40.0, 30.0], dtype=np.float32),
    "F": np.array([70.0, 20.0, 50.0], dtype=np.float32),
    "D": np.array([30.0, 10.0, -20.0], dtype=np.float32),
    "L": np.array([65.0, -10.0, 25.0], dtype=np.float32),
    "B": np.array([45.0, 5.0, -45.0], dtype=np.float32),
}

EXPECTED = "".join(face * 9 for face in config.FACES)


def stickers_for(labels: str) -> list[np.ndarray]:
    return [PALETTE[label].copy() for label in labels]


def test_kmeans_recovers_nine_of_each_colour():
    assert classify.classify_kmeans(stickers_for(EXPECTED), PALETTE) == list(EXPECTED)


def test_kmeans_is_deterministic():
    stickers = stickers_for(EXPECTED)
    assert classify.classify_kmeans(stickers, PALETTE) == classify.classify_kmeans(
        stickers, PALETTE
    )


def test_kmeans_does_not_depend_on_palette_order():
    reversed_palette = dict(reversed(list(PALETTE.items())))
    assert classify.classify_kmeans(stickers_for(EXPECTED), reversed_palette) == list(
        EXPECTED
    )


def test_assemble_uses_kmeans_when_selected():
    face_stickers = {
        face: stickers_for(face * 9) for face in config.FACES
    }
    assert assemble(face_stickers, PALETTE, classify_method="kmeans") == EXPECTED
