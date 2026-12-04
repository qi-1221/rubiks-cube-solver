"""Paths, face order and thresholds for the vision pipeline.

No I/O and no cv2 imports here, so importing this module never pulls in cv2.
"""

from __future__ import annotations

from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[1]
DATA_DIR: Path = ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
VISION_DIR: Path = DATA_DIR / "vision"

# Kociemba order: U, R, F, D, L, B
FACES: tuple[str, ...] = ("U", "R", "F", "D", "L", "B")
PHOTO_NAME: dict[str, str] = {face: f"{position}_{face}.jpg" for position, face in enumerate(FACES, start=1)}

# Geometry
GRID: int = 3
WARP_PX: int = 900
CELL_CENTRE_FRAC: float = 0.60

# Detection thresholds
BORDER_FRAC: float = 0.03
BG_DIST_THRESHOLD: float = 30.0
MIN_AREA_FRAC: float = 0.30
MAX_AREA_FRAC: float = 0.98

# Quad acceptance band
MIN_QUAD_AREA_FRAC: float = 0.075
MAX_QUAD_AREA_FRAC: float = 0.90
MIN_EDGE_RATIO: float = 0.70

# Hull squareness gate, used before fitting a quad to a contour
MIN_HULL_RECTANGULARITY: float = 0.72
MIN_HULL_SIDE_RATIO: float = 0.70

# Corner-angle gate: max |cos| of any quad corner, where 0 is a right angle.
# 0.35 rejects quads whose corners are more than about 20 degrees off square.
MAX_CORNER_COS: float = 0.35

# Shadow rejection: darker than the background in Lab L but still nearly the
# same chroma, unlike a coloured sticker.
SHADOW_L_DELTA: float = 8.0
SHADOW_CHROMA_MAX: float = 6.0

#: Colour anchors in sRGB, used only to name a captured centre sticker.
#: The sampler works in Lab, so these are converted at use time.
COLOUR_ANCHOR_RGB: dict[str, tuple[int, int, int]] = {
    "white": (245, 245, 245),
    "red": (200, 30, 40),
    "green": (0, 155, 70),
    "yellow": (250, 210, 30),
    "orange": (240, 120, 20),
    "blue": (0, 70, 170),
}

#: Neighbouring centres per face, from the README capture protocol. These set
#: the orientation of each face, so the 3x3 read order matches Kociemba.
FACE_GUIDE: dict[str, dict[str, str]] = {
    "U": {"above": "B", "right": "R", "below": "F", "left": "L"},
    "R": {"above": "U", "right": "B", "below": "D", "left": "F"},
    "F": {"above": "U", "right": "R", "below": "D", "left": "L"},
    "D": {"above": "F", "right": "R", "below": "B", "left": "L"},
    "L": {"above": "U", "right": "F", "below": "D", "left": "B"},
    "B": {"above": "U", "right": "F", "below": "D", "left": "R"},
}
