import math
from functools import lru_cache

import pygame

from .lantern_warden_effects import _fog_puff, _unit


AMBER = (196, 105, 40)
AMBER_GLOW = (237, 155, 62)
OLIVE = (121, 151, 43)
LIME = (204, 222, 87)
PALE = (244, 245, 164)


def _soft_pool(surface, center, width, height, color):
    source = _fog_puff(24, color)
    mist = pygame.transform.smoothscale(source, (max(1, round(width)), max(1, round(height))))
    surface.blit(mist, mist.get_rect(center=(round(center[0]), round(center[1]))))


def _crescent(surface, center, radius, start, span, thickness, color, seed):
    outside, inside = [], []
    for index in range(25):
        t = index / 24
        angle = start + span * t
        ripples = 1 + 0.13 * math.sin(angle * 7 + seed) + 0.07 * math.sin(angle * 13 - seed)
        taper = math.sin(math.pi * t) ** 0.8
        for points, side in ((outside, 0.5), (inside, -0.5)):
            edge = radius * ripples + side * thickness * taper
            points.append((center[0] + math.cos(angle) * edge, center[1] + math.sin(angle) * edge * 0.82))
    pygame.draw.polygon(surface, color, outside + inside[::-1])


@lru_cache(maxsize=256)
def ground_warning(size, variant, frame, phase):
    extent = size * 2
    surface = pygame.Surface((extent, extent), pygame.SRCALPHA)
    cycle = math.tau * frame / 16
    seed = variant * 31 + 5
    center = (extent * 0.5, extent * 0.53)
    if phase == 1:
        _soft_pool(surface, center, extent * 0.94, extent * 0.78, (39, 20, 13))
        _soft_pool(surface, center, extent * 0.69, extent * 0.55, (94, 43, 17))
        for index in range(3):
            angle = index * math.tau / 3 + variant * 0.69 + math.sin(cycle + index) * 0.13
            radius = extent * (0.33 + 0.075 * _unit(seed, index))
            _crescent(surface, center, radius, angle, 1.55, extent * 0.083, (*AMBER, 147), seed + index)
            _crescent(surface, center, radius, angle + 0.26, 1.02, extent * 0.029, (*AMBER_GLOW, 220), seed + index)
    else:
        _soft_pool(surface, center, extent * 0.98, extent * 0.88, (32, 45, 13))
        _soft_pool(surface, center, extent * 0.74, extent * 0.62, (86, 110, 26))
        for index in range(5):
            angle = index * math.tau / 5 + variant * 0.48 + math.sin(cycle + index * 1.4) * 0.24
            radius = extent * (0.22 + 0.18 * _unit(seed, index + 10))
            _crescent(surface, center, radius, angle, 1.47, extent * 0.13, (48, 66, 20, 218), seed + index)
            _crescent(surface, center, radius, angle + 0.12, 1.13, extent * 0.073, (*LIME, 220), seed + index)
            _crescent(surface, center, radius, angle + 0.34, 0.68, extent * 0.023, (*PALE, 235), seed + index)
    spark_color = AMBER_GLOW if phase == 1 else PALE
    for index in range(4 if phase == 1 else 8):
        angle = math.tau * _unit(seed, index + 41) + math.sin(cycle + index) * 0.33
        radius = extent * (0.2 + _unit(seed, index + 63) * 0.24)
        point = (round(center[0] + math.cos(angle) * radius), round(center[1] + math.sin(angle) * radius * 0.74))
        opacity = round(98 + 105 * (0.5 + 0.5 * math.sin(cycle + index * 1.7)))
        pygame.draw.circle(surface, (*spark_color, opacity), point, max(2, extent // 49))
    return pygame.transform.smoothscale(surface, (size, size))
