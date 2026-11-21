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
BG_DIST_THRESHOLD: float = 35.0
MIN_AREA_FRAC: float = 0.30
MAX_AREA_FRAC: float = 0.98
