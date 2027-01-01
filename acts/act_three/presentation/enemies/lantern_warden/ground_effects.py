import math
from functools import lru_cache

import pygame

from .lantern_warden_effects import _fog_puff, _unit


BRONZE = (148, 112, 74)
ASH = (216, 188, 150)
OLIVE = (110, 116, 36)
SULFUR = (197, 204, 62)
PALE = (239, 235, 125)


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
        _soft_pool(surface, center, extent * 0.98, extent * 0.91, (34, 26, 24))
        _soft_pool(surface, center, extent * 0.76, extent * 0.66, (77, 54, 41))
        for index in range(3):
            angle = index * math.tau / 3 + variant * 0.69 + math.sin(cycle + index) * 0.11
            radius = extent * (0.29 + 0.10 * _unit(seed, index))
            _crescent(surface, center, radius, angle, 1.72, extent * 0.15, (31, 24, 24, 223), seed + index)
            _crescent(surface, center, radius * 1.06, angle + 0.12, 1.23, extent * 0.064, (*BRONZE, 202), seed + index)
            _crescent(surface, center, radius * 1.10, angle + 0.53, 0.67, extent * 0.027, (*ASH, 191), seed + index)
    else:
        _soft_pool(surface, center, extent * 0.99, extent * 0.93, (38, 41, 15))
        _soft_pool(surface, center, extent * 0.75, extent * 0.73, (91, 97, 27))
        for index in range(4):
            angle = index * math.tau / 4 + variant * 0.48 + math.sin(cycle + index * 1.4) * 0.26
            radius = extent * (0.29 + 0.08 * _unit(seed, index + 10))
            curl = (center[0] + math.cos(angle) * extent * 0.045,
                    center[1] + math.sin(angle) * extent * 0.045)
            flare = (1 + math.sin(cycle - index * 1.2)) / 2
            _crescent(surface, curl, radius, angle, 1.91, extent * 0.17, (38, 42, 18, 213), seed + index)
            _crescent(surface, curl, radius, angle + 0.12, 1.56, extent * 0.13, (*OLIVE, 203), seed + index)
            _crescent(surface, curl, radius, angle + 0.34, 1.02, extent * 0.051, (*SULFUR, round(172 + 60 * flare)), seed + index)
            _crescent(surface, curl, radius, angle + 0.65, 0.45, extent * 0.024, (*PALE, round(141 + 82 * flare)), seed + index)
    spark_color = ASH if phase == 1 else PALE
    for index in range(4 if phase == 1 else 8):
        angle = math.tau * _unit(seed, index + 41) + math.sin(cycle + index) * 0.33
        radius = extent * (0.2 + _unit(seed, index + 63) * 0.24)
        point = (round(center[0] + math.cos(angle) * radius), round(center[1] + math.sin(angle) * radius * 0.74))
        opacity = round(75 + 125 * (0.5 + 0.5 * math.sin(cycle + index * 1.7)))
        pygame.draw.circle(surface, (*spark_color, opacity), point, max(2, extent // 58 + index % 2))
    return pygame.transform.smoothscale(surface, (size, size))
