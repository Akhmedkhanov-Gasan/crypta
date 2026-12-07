from functools import lru_cache

import pygame
import resource_store as resources

from acts.act_three.abilities.catalog import SUBCLASS_DEFINITIONS
from presentation.layout import ACT_THREE_TILE_SIZE, ASSET_ROOT, PROJECT_ROOT


@lru_cache(maxsize=12)
def frames(kind):
    if kind == "wall":
        root = PROJECT_ROOT / "assets/maps/act_3/rooms/secrets/hidden_passage"
        pattern = "wall_passage_open_*.png"
    elif kind in SUBCLASS_DEFINITIONS:
        root = ASSET_ROOT / "act_3/player" / kind / "enter_passage"
        pattern = "enter_passage_*.png"
    else:
        root = ASSET_ROOT / "act_3/npcs/prisoner" / kind
        pattern = "*.png"
    sources = sorted(resources.glob_resources(root, pattern))
    if not sources:
        raise ValueError(f"Missing hidden passage animation: {root}")
    if kind in SUBCLASS_DEFINITIONS and len(sources) != 8:
        raise ValueError(f"Hidden passage animation requires eight frames: {root}")
    result = []
    for path in sources:
        image = resources.load_image(path).convert_alpha()
        size = (round(image.get_width() * ACT_THREE_TILE_SIZE / 64),
                round(image.get_height() * ACT_THREE_TILE_SIZE / 64))
        result.append(pygame.transform.scale(image, size))
    return tuple(result)


def frame(kind, elapsed, duration, loop=False):
    animation = frames(kind)
    index = max(0, int(elapsed * len(animation) / max(1, duration)))
    return animation[index % len(animation) if loop else min(index, len(animation) - 1)]
