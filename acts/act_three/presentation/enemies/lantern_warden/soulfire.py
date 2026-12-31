import math
from functools import lru_cache

import pygame

from .ground_effects import LIME, OLIVE, PALE, _soft_pool
from .lantern_warden_effects import _unit
from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=128)
def _flame(size, frame, variant, fading):
    extent = size * 2
    surface = pygame.Surface((extent, extent), pygame.SRCALPHA)
    cycle = frame * math.tau / 16
    power = 0.78 if fading else 1.0
    _soft_pool(surface, (extent * 0.5, extent * 0.74), extent * 0.96, extent * 0.47, (38, 51, 17))
    _soft_pool(surface, (extent * 0.5, extent * 0.70), extent * 0.67, extent * 0.37, (108, 128, 31))
    for index in range(6):
        x = extent * (0.20 + 0.60 * _unit(variant, index + 18))
        y = extent * (0.65 + 0.17 * _unit(variant, index + 27))
        phase = cycle + index * 2.17
        sway = 0.09 * math.sin(phase)
        rise = extent * (0.27 + 0.25 * _unit(variant, index + 54) + 0.065 * math.cos(phase)) * power
        width = extent * (0.075 + 0.045 * _unit(variant, index + 73))
        _flame_tongue(surface, x, y, rise, width, sway, (*OLIVE, 202))
        _flame_tongue(surface, x, y, rise * 0.74, width * 0.66, sway + 0.02, (*LIME, 225))
        _flame_tongue(surface, x, y, rise * 0.44, width * 0.35, sway, (*PALE, 242))
    for index in range(9):
        life = (frame / 16 + _unit(variant, index + 111)) % 1
        x = extent * (0.23 + 0.54 * _unit(variant, index + 132) + 0.06 * math.sin(life * 4 + index))
        y = extent * (0.72 - life * 0.65)
        radius = max(2, round(extent * (0.014 + 0.01 * (1 - life))))
        pygame.draw.circle(surface, (*PALE, round(210 * math.sin(life * math.pi))), (round(x), round(y)), radius)
    result = pygame.transform.smoothscale(surface, (size, size))
    if fading:
        result.set_alpha(195)
    return result


def _flame_tongue(surface, x, y, height, width, sway, color):
    left, right = [], []
    for index in range(21):
        t = index / 20
        curve = height * (sway * math.sin(t * math.pi * 1.5) + 0.13 * t * math.sin(t * 5))
        spread = width * (1 - t) ** 1.15 * (0.79 + 0.21 * math.sin(t * math.pi))
        left.append((x + curve - spread, y - height * t))
        right.append((x + curve + spread, y - height * t))
    pygame.draw.polygon(surface, color, left + right[::-1])


def draw_soulfire(context, now):
    size = ACT_THREE_TILE_SIZE
    for (x, y), turns in context.floor.lantern_warden_soulfire.items():
        if (x, y) not in context.floor.visible_cells:
            continue
        variant = (x * 17 + y * 31) % 4
        image = _flame(size, (now // 68 + variant * 3) % 16, variant, turns == 1)
        context.view_surface.blit(image, (x * size - context.camera_x, y * size - context.camera_y))
