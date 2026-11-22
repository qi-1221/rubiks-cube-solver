"""Colour classification methods for sampled stickers."""

from __future__ import annotations

import numpy as np


# Palette lookup
def nearest(patch: np.ndarray, palette: dict[str, np.ndarray]) -> str:
    """Return the face label of the nearest palette color to the patch."""
    min_dist = float("inf")
    nearest_face = None
    for face, color in palette.items():
        dist = np.linalg.norm(patch - color)
        if dist < min_dist:
            min_dist = dist
            nearest_face = face
    return nearest_face



# Classification methods
def classify_anchors(stickers: list[np.ndarray], palette: dict[str, np.ndarray]) -> list[str]:
    return [nearest(sticker, palette) for sticker in stickers]

def classify_kmeans(stickers: list[np.ndarray], palette: dict[str, np.ndarray]) -> list[str]: ...
def classify_hungarian(stickers: list[np.ndarray], palette: dict[str, np.ndarray]) -> list[str]: ...
