"""Run the vision pipeline on one cube state."""

from __future__ import annotations

import sys

import cv2
from vision import config
from vision.pipeline import load_image, warp_face, detect_face
from vision.draw import show, draw_quad, draw_grid


def main() -> int:
    state = sys.argv[1] if len(sys.argv) > 1 else "s001"
    face = sys.argv[2] if len(sys.argv) > 2 else config.FACES[0]
    path = config.RAW_DIR / state / config.PHOTO_NAME[face]

    image = load_image(path)
    quad = detect_face(image)
    if quad is None:
        print(f"Face not detected in {path}")
        return 1
    wraped_face = warp_face(image, quad)
    drawn_image = draw_grid(wraped_face)
    show(drawn_image, f"Detected face {face} in {state}")
    cv2.waitKey(0)
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
