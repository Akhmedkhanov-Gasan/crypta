from functools import lru_cache
from types import SimpleNamespace

import pygame

from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=6)
def effect_surface(name, size):
    return pygame.Surface(size, pygame.SRCALPHA)


class TerrainLayers:
    def __init__(self, floor):
        self.floor = floor
        width = len(floor.map[0]) * ACT_THREE_TILE_SIZE
        height = len(floor.map) * ACT_THREE_TILE_SIZE
        self.static = pygame.Surface((width, height), pygame.SRCALPHA)
        self.dynamic = pygame.Surface((width, height), pygame.SRCALPHA)
        self.context = SimpleNamespace(camera_x=0, camera_y=0, view_width=width,
                                       view_height=height, view_surface=self.dynamic)
        self.signature = None
        self.animation_token = None


_TERRAIN = None


def terrain_layers(floor):
    global _TERRAIN
    if _TERRAIN is None or _TERRAIN.floor is not floor:
        _TERRAIN = TerrainLayers(floor)
    return _TERRAIN
