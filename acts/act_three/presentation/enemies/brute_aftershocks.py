from functools import lru_cache
import math

import pygame

from acts.act_three.enemies.brute_aftershocks import ERUPTION_DURATION_MS
from acts.act_three.presentation.enemies.telegraph_art import _crescent, _disc, _ribbon
from acts.act_three.presentation.view import _view_position
from presentation.layout import ACT_THREE_TILE_SIZE


def _fissure(surface, points, size, pulse):
    _ribbon(surface, points, (15, 10, 13, 220), size * 0.075)
    _ribbon(surface, points, (97, 31, 29, 170), size * 0.042)
    _ribbon(surface, points, (178, 76, 51, round(105 + pulse * 70)), size * 0.012)


@lru_cache(maxsize=128)
def _warning(size, frame, variant):
    layer = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
    pulse = 0.5 + math.sin(frame * math.tau / 32) * 0.5
    center = pygame.Vector2(size * 0.5, size * 0.54)
    for index in range(4):
        angle = index * math.tau / 4 + variant * 0.19 + 0.4
        radial = pygame.Vector2(math.cos(angle), math.sin(angle) * 0.80)
        side = pygame.Vector2(-radial.y, radial.x)
        start = center + radial * size * 0.10
        end = center + radial * size * 0.42
        first = center + radial * size * 0.31 + side * size * 0.12
        second = center + radial * size * 0.20 - side * size * 0.14
        _fissure(layer, (start, first, second, end), size, pulse)
        branch = center + radial * size * 0.27
        _fissure(layer, (branch, branch + side * size * 0.10,
                        end - radial * size * 0.05, end + side * size * 0.08), size * 0.55, pulse)
        _crescent(layer, center, size * 0.46, angle - 0.30, 0.65,
                  (160, 61, 43, round(135 + pulse * 45)), size * 0.018, 0.86)
        _disc(layer, (195, 99, 63, round(100 + pulse * 70)),
              center + radial * size * (0.31 + pulse * 0.025), size * 0.013)
    for index in range(8):
        radius = size * (0.12 - index * 0.011)
        _disc(layer, (133, 41, 33, round(8 + index * 3 + pulse * 5)), center, radius)
    return pygame.transform.smoothscale(layer, (size, size))


@lru_cache(maxsize=96)
def _eruption(size, frame, variant):
    extent = round(size * 1.8)
    layer = pygame.Surface((extent * 3, extent * 3), pygame.SRCALPHA)
    progress = frame / 31
    fade = (1 - progress) ** 1.5
    center = pygame.Vector2(size * 0.90, size * 1.04)
    for index in range(3):
        radius = size * (0.13 + progress * (0.39 + index * 0.06))
        for side in range(3):
            angle = side * math.tau / 3 + index * 0.7 + variant * 0.3
            _crescent(layer, center, radius, angle, 1.66,
                      (122 + index * 21, 46 + index * 17, 36 + index * 9, round(170 * fade)),
                      size * (0.065 - index * 0.014), 0.50)
    for index in range(5):
        angle = index * 2.39996 + variant
        drift = pygame.Vector2(math.cos(angle) * size * 0.17, math.sin(angle) * size * 0.06)
        root = center + drift
        rise = size * math.sin(min(1, progress * 1.5) * math.pi / 2) * (0.42 + index % 3 * 0.10)
        side = -1 if index % 2 else 1
        tip = root + pygame.Vector2(side * size * progress * 0.18, -rise)
        points = (root, root + pygame.Vector2(side * size * 0.25, -rise * 0.18),
                  tip + pygame.Vector2(-side * size * 0.16, -size * 0.04), tip)
        _ribbon(layer, points, (38, 21, 23, round(150 * fade)), size * 0.12)
        _ribbon(layer, points, (130, 44, 33, round(170 * fade)), size * 0.055)
        _ribbon(layer, points, (200, 100, 57, round(175 * fade)), size * 0.012)
    for index in range(9):
        angle = index * 2.39996 + variant * 0.7
        radial = pygame.Vector2(math.cos(angle), math.sin(angle) * 0.48)
        point = center + radial * size * progress * (0.35 + index % 3 * 0.15)
        point.y += size * (progress ** 2 * 0.31 - math.sin(progress * math.pi) * 0.31)
        _disc(layer, (77, 41, 36, round(190 * fade)), point, size * (0.013 + index % 3 * 0.006))
        _disc(layer, (193, 92, 54, round(210 * fade)), point, size * 0.009)
    return pygame.transform.smoothscale(layer, (extent, extent))


def draw_aftershock_warnings(context, current_time):
    size = ACT_THREE_TILE_SIZE
    by_cell = {}
    for shock in context.floor.act_three_brute_aftershocks:
        if shock["phase"] != "warning":
            continue
        for cell in shock["cells"]:
            if cell in context.floor.visible_cells:
                by_cell.setdefault(cell, shock)
    for cell, shock in by_cell.items():
        elapsed = max(0, current_time - shock["created_at"])
        frame = elapsed // 65 % 32
        variant = (cell[0] * 17 + cell[1] * 31) % 4
        marker = _warning(size, frame, variant)
        context.view_surface.blit(marker, _view_position(*cell, context.camera_x, context.camera_y))


def draw_aftershock_eruptions(context, current_time):
    size = ACT_THREE_TILE_SIZE
    by_cell = {}
    for shock in context.floor.act_three_brute_aftershocks:
        if shock["phase"] != "erupting":
            continue
        elapsed = current_time - shock["erupted_at"]
        if not 0 <= elapsed < ERUPTION_DURATION_MS:
            continue
        for cell in shock["cells"]:
            if cell in context.floor.visible_cells:
                by_cell.setdefault(cell, elapsed)
    for cell, elapsed in by_cell.items():
        frame = min(31, int(elapsed * 32 / ERUPTION_DURATION_MS))
        variant = (cell[0] * 17 + cell[1] * 31) % 3
        position = _view_position(*cell, context.camera_x, context.camera_y)
        context.view_surface.blit(_eruption(size, frame, variant),
                                  (round(position[0] - size * 0.40), round(position[1] - size * 0.50)))
