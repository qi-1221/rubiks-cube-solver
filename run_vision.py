"""Run the vision pipeline on one cube state."""

from __future__ import annotations

import sys

from vision import config
from vision.pipeline import load_image


def main() -> int:
    state = sys.argv[1] if len(sys.argv) > 1 else "s001"
    face = sys.argv[2] if len(sys.argv) > 2 else config.FACES[0]
    path = config.RAW_DIR / state / config.PHOTO_NAME[face]
    print(f"Loading {path}")
    load_image(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
