"""OpenCV drawing helpers for the vision pipeline."""

from __future__ import annotations

import cv2
import numpy as np


# Overlays
def draw_quad(image: np.ndarray, quad: np.ndarray) -> np.ndarray: ...
def draw_grid(face: np.ndarray) -> np.ndarray: ...


# Display
def show(image: np.ndarray, title: str, max_side: int = 900) -> None: ...
def contact_sheet(images: list[np.ndarray]) -> np.ndarray: ...
