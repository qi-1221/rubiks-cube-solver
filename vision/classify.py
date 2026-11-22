"""Colour classification methods for sampled stickers."""

from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans
from scipy.optimize import linear_sum_assignment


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

def classify_kmeans(stickers: list[np.ndarray], palette: dict[str, np.ndarray]) -> list[str]:
    """Classify stickers using KMeans clustering with the palette as initial centroids."""
    initial_centroids = np.array(list(palette.values()))
    kmeans = KMeans(n_clusters=6, init=initial_centroids, n_init=1)
    kmeans.fit(stickers)
    labels = kmeans.labels_
    face_labels = list(palette.keys())
    return [face_labels[label] for label in labels]

def classify_hungarian(stickers: list[np.ndarray], palette: dict[str, np.ndarray]) -> list[str]:
    """Classify stickers using the Hungarian algorithm to minimize total distance to palette."""
    expanded_labels = []
    expanded_colors = []
    for label, color in palette.items():
        expanded_labels.extend([label] * 9)
        expanded_colors.extend([color] * 9)

    cost_matrix = np.zeros((len(stickers), len(expanded_colors)))
    for i, sticker in enumerate(stickers):
        for j, color in enumerate(expanded_colors):
            cost_matrix[i, j] = np.linalg.norm(sticker - color)

    row_ind, col_ind = linear_sum_assignment(cost_matrix)
    return [expanded_labels[j] for j in col_ind]
