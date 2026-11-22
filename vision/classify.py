"""Colour classification methods for sampled stickers."""

from __future__ import annotations

import numpy as np


# Palette lookup
def nearest(patch: np.ndarray, palette: dict[str, np.ndarray]) -> str: ...


# Classification methods
def classify_anchors(stickers: list[dict[str, object]]) -> list[str]: ...
def classify_kmeans(stickers: list[dict[str, object]]) -> list[str]: ...
def classify_hungarian(stickers: list[dict[str, object]]) -> list[str]: ...
