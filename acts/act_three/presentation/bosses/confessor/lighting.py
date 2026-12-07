from functools import lru_cache

import pygame

from acts.act_three.presentation.enemies.directional import world_position
from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=8)
def _light(size):
    surface = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
    for radius in range(size, 0, -2):
        strength = (1 - radius / size) ** .55
        pygame.draw.circle(surface, (0, 0, 0, round(strength * 255)), (size, size), radius)
    return surface


def reveal_actors(fog, floor, camera_x, camera_y):
    encounter = floor.confessor_encounter
    size = ACT_THREE_TILE_SIZE
    now = pygame.time.get_ticks()
    home = encounter["home"]
    entering = encounter["phase"] in ("torment", "warned") or encounter["scene"] in ("warning", "separate")
    enemy = encounter["enemy"]
    points = []
    if enemy.health > 0:
        points.append((home[0] * size + size / 2, home[1] * size + size * .45, 1.45 if entering else 1.1))
    if enemy.health > 0 or (encounter["scene"] == "death" and encounter["elapsed"] < 2250):
        x, y = world_position(enemy, now, 320, size)
        points.append((x + size / 2, y + size * .45, 1.65 if entering else 1.2))
        if enemy.footprint_height > 1:
            points.append((x + size / 2, y + size * 1.12, 1.4 if entering else 1.0))
    for x, y, scale in points:
        radius = round(size * scale)
        fog.blit(_light(radius), (round(x - camera_x - radius), round(y - camera_y - radius)),
                 special_flags=pygame.BLEND_RGBA_SUB)
