from functools import lru_cache
import math

import pygame

from acts.act_three.presentation.enemies.telegraph_art import _PALETTES, _crescent, _finish, _ribbon
from acts.act_three.presentation.view import _view_position
from presentation.layout import ACT_THREE_TILE_SIZE
from acts.act_three.presentation.enemies.armored_presence import PRESENCE_COLORS


def draw_armor_bar(surface, rectangle, enemy):
    if enemy.armor <= 0:
        return
    width = max(1, round(rectangle.width * enemy.armor / max(1, enemy.max_armor)))
    pygame.draw.rect(surface, (10, 14, 19), rectangle)
    for row in range(rectangle.height):
        brightness = (112, 194, 143, 83, 57, 47)[min(row, 5)]
        pygame.draw.line(surface, (brightness, min(220, brightness + 8), min(224, brightness + 14)),
                         (rectangle.x, rectangle.y + row), (rectangle.x + width - 1, rectangle.y + row))
    for x in range(rectangle.x + 7, rectangle.x + width - 1, 9):
        pygame.draw.line(surface, (29, 35, 41), (x, rectangle.top + 1), (x - 2, rectangle.bottom - 1))


def draw_armor_impact(surface, enemy, position, current_time):
    if not enemy.is_armored or enemy.health <= 0:
        return
    elapsed = current_time - max(enemy.armor_hit_started_at, enemy.armor_broken_started_at)
    if not 0 <= elapsed < 650 or enemy.armor_hit_started_at < 0:
        return
    broken = enemy.armor_broken_started_at == enemy.armor_hit_started_at
    progress = elapsed / 650
    size = ACT_THREE_TILE_SIZE
    layer = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
    center = pygame.Vector2(size * 1.5, size * 1.45)
    dark, light = PRESENCE_COLORS.get(enemy.type, ((51, 62, 74), (155, 174, 180)))
    for index in range(11 if broken else 6):
        angle = index * 2.39996 + (enemy.column * 13 + enemy.row) * 0.1
        direction = pygame.Vector2(math.cos(angle), math.sin(angle) * 0.65)
        reach = size * progress * (0.65 if broken else 0.38) * (0.7 + index % 3 * 0.18)
        point = center + direction * reach + pygame.Vector2(0, progress ** 2 * size * 0.35)
        opacity = round(210 * (1 - progress) ** 2)
        tail = point - direction * max(1, size * 0.10 * (1 - progress))
        bend = pygame.Vector2(-direction.y, direction.x) * size * 0.035
        points = (tail / 3, (tail + bend) / 3, (point + bend) / 3, point / 3)
        _ribbon(layer, points, (*dark, round(opacity * 0.55)), size * 0.015)
        _ribbon(layer, points, (*light, opacity), size * 0.005)
    surface.blit(layer, (round(position[0] - size), round(position[1] - size)))


@lru_cache(maxsize=64)
def _seal_art(size, frame, active):
    surface = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
    pulse = 0.5 + math.sin(frame * math.tau / 32) * 0.5
    color = (151, 186, 145, round((190 if active else 100) + pulse * 25))
    center = size * 0.5, size * 0.67
    for index in range(3):
        radius = size * (0.25 + index * 0.045)
        _crescent(surface, center, radius, index * 2.1 + 0.15, 1.85,
                  color, size * 0.021, 0.48)
    if active:
        for side in (-1, 1):
            x = size * (0.5 + side * 0.24)
            points = ((x, size * 0.77), (x + side * size * 0.10, size * 0.40),
                      (size * (0.5 + side * 0.12), size * 0.14), (size * 0.5, size * 0.09))
            _ribbon(surface, points, (12, 24, 18, 235), size * 0.11, False)
            _ribbon(surface, points, color, size * 0.025)
        _ribbon(surface, ((size * 0.28, size * 0.66), (size * 0.50, size * 0.27),
                          (size * 0.50, size * 0.91), (size * 0.72, size * 0.38)),
                (159, 183, 151, 160), size * 0.018)
    return _finish(surface, size)


def draw_armored_world_effects(context, current_time):
    size = ACT_THREE_TILE_SIZE
    frame = int(current_time // 80) % 32
    for seal in context.floor.act_three_seals:
        for cell in seal["cells"]:
            if cell in context.floor.visible_cells:
                context.view_surface.blit(_seal_art(size, frame, True),
                                          _view_position(*cell, context.camera_x, context.camera_y))
    for enemy in context.floor.enemies:
        elapsed = current_time - enemy.attack_animation_started_at
        mode = enemy.attack_effect_mode or ""
        if not enemy.is_armored or not mode.startswith("iron_") or not 0 <= elapsed < 420:
            continue
        progress = elapsed / 420
        rgb = _PALETTES[enemy.type]
        for cell in enemy.attack_effect_positions:
            if cell not in context.floor.visible_cells:
                continue
            position = _view_position(*cell, context.camera_x, context.camera_y)
            layer = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
            radius = size * (0.17 + progress * 0.26)
            for index in range(2):
                _crescent(layer, (size / 2, size / 2), radius, index * math.pi + progress * 0.8,
                          2.25, (*rgb, round(180 * (1 - progress) ** 2)), size * 0.07, 0.8)
            context.view_surface.blit(_finish(layer, size), position)
