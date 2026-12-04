"""Fixed centre-crop baseline: no detection, nine patches per photo.

The crop assumes the cube sits roughly centred and fills most of the frame.
The report states that assumption next to the comparison, because an off-centre
photo is exactly where this baseline should lose.
"""

from __future__ import annotations

import numpy as np

from vision import config, pipeline

CROP_FRAC: float = 0.60
PATCH_CENTRES: tuple[float, float, float] = (1 / 6, 3 / 6, 5 / 6)
PATCH_HALF_FRAC: float = 0.04


def sample_face_fixed_crop(image: np.ndarray) -> list[np.ndarray]:
    """Nine median Lab patches from a centred square crop, in Kociemba read order.

    Patch centres sit at ``PATCH_CENTRES`` of the crop on each axis, and each
    patch is ``2 * PATCH_HALF_FRAC`` of the crop side. Median is taken in BGR
    then converted, matching ``pipeline.sample_face``.
    """
    height, width = image.shape[:2]
    side = int(round(CROP_FRAC * min(height, width)))
    left = (width - side) // 2
    top = (height - side) // 2
    half = max(1, int(round(PATCH_HALF_FRAC * side)))

    stickers: list[np.ndarray] = []
    for centre_y in PATCH_CENTRES:
        for centre_x in PATCH_CENTRES:
            x = left + int(round(centre_x * side))
            y = top + int(round(centre_y * side))
            patch = image[max(0, y - half):y + half, max(0, x - half):x + half]
            median_bgr = np.median(patch.reshape(-1, 3), axis=0)
            lab = pipeline.to_lab_float(median_bgr.reshape(1, 1, 3)).reshape(3)
            stickers.append(lab)
    return stickers


def sample_state_fixed_crop(
    state: str,
) -> tuple[dict[str, list[np.ndarray]], dict[str, np.ndarray]]:
    """Same shape as ``pipeline.sample_state``, so ``pipeline.assemble`` accepts it."""
    state_dir = config.RAW_DIR / state
    if not state_dir.exists():
        raise FileNotFoundError(f"State directory not found: {state_dir}")

    face_stickers: dict[str, list[np.ndarray]] = {}
    centre_palette: dict[str, np.ndarray] = {}

    for face in config.FACES:
        image = pipeline.load_image(state_dir / config.PHOTO_NAME[face])
        stickers = sample_face_fixed_crop(image)
        face_stickers[face] = stickers
        centre_palette[face] = pipeline.get_centre_stickers(stickers)

    return face_stickers, centre_palette
