from pathlib import Path
import sys

import pygame

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

from aquarium_app.effects import HAS_NUMPY
from aquarium_app.game import Game


def main():
    pygame.init()
    pygame.font.init()

    print("==========================================")
    print("Aquarium Simulator v2")
    print(f"NumPy shaders: {'enabled' if HAS_NUMPY else 'fallback'}")
    print("Controls: S shop | P pause | G glass | ESC cancel")
    print("==========================================")

    Game().run()


if __name__ == "__main__":
    main()
