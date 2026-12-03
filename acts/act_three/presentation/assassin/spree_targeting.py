import math
from collections import Counter

import pygame

from acts.act_three.presentation.view import _view_position
from acts.act_three.rune_master.definitions import has_ability_rune
from logic import get_enemy_occupied_positions
from presentation.layout import ACT_THREE_TILE_SIZE


_PALETTES = {
    "normal": ((63, 44, 91), (155, 136, 201), (224, 218, 242)),
    "carnage": ((83, 15, 35), (194, 53, 81), (247, 170, 161)),
    "executioner": ((77, 51, 28), (199, 156, 89), (255, 234, 185)),
}


def _crescent(layer, center, radius, color, offset):
    x, y = center
    pygame.draw.circle(layer, color, (x, y), radius)
    pygame.draw.circle(layer, (0, 0, 0, 0), (x + offset[0], y + offset[1]), radius - 1)


def _sigil(style, pulse):
    icon = pygame.Surface((44, 36), pygame.SRCALPHA)
    dark, edge, light = _PALETTES[style]
    alpha = round(190 + pulse * 45)
    pygame.draw.circle(icon, (*dark, 65), (22, 18), 14)
    if style == "carnage":
        for index in range(3):
            angle = index * math.tau / 3 - math.pi / 2
            center = (round(22 + math.cos(angle) * 5), round(18 + math.sin(angle) * 5))
            petal = pygame.Surface((24, 24), pygame.SRCALPHA)
            _crescent(petal, (12, 12), 8, (*edge, alpha), (3, -2))
            petal = pygame.transform.rotate(petal, -index * 120)
            icon.blit(petal, petal.get_rect(center=center))
        pygame.draw.circle(icon, (*light, alpha), (22, 18), 2)
    elif style == "executioner":
        _crescent(icon, (22, 17), 11, (*edge, alpha), (3, -3))
        pygame.draw.circle(icon, (*light, alpha), (22, 17), 3)
        pygame.draw.circle(icon, (*dark, 255), (22, 17), 1)
    else:
        eye = pygame.Rect(12, 12, 20, 12)
        pygame.draw.ellipse(icon, (*edge, alpha), eye, 1)
        pygame.draw.ellipse(icon, (*dark, 200), eye.inflate(-4, -3))
        pygame.draw.circle(icon, (*light, alpha), (22, 18), 3)
    return icon


def draw_rune_spree_targets(surface, player, floor, camera_x, camera_y, current_time):
    if not player.ultimate_aiming:
        return False
    executioner = has_ability_rune(player, "rune_of_the_executioner")
    style = "executioner" if executioner else "carnage" if has_ability_rune(player, "rune_of_carnage") else "normal"
    dark, edge, light = _PALETTES[style]
    counts = Counter(player.ultimate_targets)
    tile = ACT_THREE_TILE_SIZE
    for enemy in floor.enemies:
        count = counts[enemy.name]
        if enemy.health <= 0 or not count:
            continue
        cells = get_enemy_occupied_positions(enemy)
        left = min(cell[0] for cell in cells)
        top = min(cell[1] for cell in cells)
        width = enemy.footprint_width * tile
        height = enemy.footprint_height * tile
        margin = 36
        layer = pygame.Surface((width + margin * 2, height + margin * 2), pygame.SRCALPHA)
        center_x = margin + width // 2
        feet_y = margin + round(height * 0.81)
        pulse = (math.sin(current_time / 370 + enemy.column * 0.4) + 1) / 2
        ring_width = min(100, max(30, width - 14))
        ring = pygame.Rect(0, 0, ring_width, 16)
        ring.center = (center_x, feet_y)
        pygame.draw.ellipse(layer, (*dark, 55), ring.inflate(10, 8))
        pygame.draw.ellipse(layer, (*dark, 90), ring)
        for index in range(2 if style != "carnage" else 3):
            angle = index * math.tau / (2 if style != "carnage" else 3) + math.sin(current_time / 900) * 0.1
            pygame.draw.arc(layer, (*edge, round(155 + pulse * 50)), ring, angle + 0.15, angle + 1.45, 2)
            pygame.draw.arc(layer, (*light, 135), ring, angle + 0.28, angle + 0.8, 1)

        icon = _sigil(style, pulse)
        icon_center = (center_x, margin - 7)
        layer.blit(icon, icon.get_rect(center=icon_center))
        if not executioner:
            for index in range(count):
                angle = math.pi * 0.18 + (index + 0.5) / count * math.pi * 0.64
                x = round(center_x - math.cos(angle) * 18)
                y = round(margin - 7 + math.sin(angle) * 15)
                pygame.draw.circle(layer, (*dark, 230), (x, y), 3)
                pygame.draw.circle(layer, (*light, 230), (x, y), 2)
        for index in range(3):
            phase = (current_time / 1700 + index / 3) % 1
            x = center_x + math.sin(index * 2.4) * ring_width * 0.35
            y = feet_y - phase * 12
            pygame.draw.circle(layer, (*edge, round(70 * math.sin(phase * math.pi))), (round(x), round(y)), 1)
        position = _view_position(left, top, camera_x, camera_y)
        surface.blit(layer, (round(position[0]) - margin, round(position[1]) - margin))
    return True
