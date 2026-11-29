import math

import pygame

from acts.act_two.settings import FIRE_BOMB_FLIGHT_MS
from presentation.item_flight import item_arc_point
from presentation.layout import ACT_THREE_TILE_SIZE


THROW_FLIGHT_MS = FIRE_BOMB_FLIGHT_MS
THROWN_EFFECT_ITEMS = {
    "fire_impact": "fire_bomb",
    "flash_bomb": "flash_bomb",
    "blast_charge": "blast_charge",
}
THROWN_ITEMS = frozenset(THROWN_EFFECT_ITEMS.values())


def _center(context, cell):
    half = ACT_THREE_TILE_SIZE // 2
    return (cell[0] * ACT_THREE_TILE_SIZE - context.camera_x + half,
            cell[1] * ACT_THREE_TILE_SIZE - context.camera_y + half)


def draw_throw_trajectory(context, origin, target, color):
    start, end = _center(context, origin), _center(context, target)
    for index in range(0, 32, 3):
        first = item_arc_point(start, end, index / 32)
        last = item_arc_point(start, end, min(1, (index + 1) / 32))
        pygame.draw.line(context.view_surface, (15, 12, 13), first, last, 3)
        pygame.draw.line(context.view_surface, color, first, last, 1)


def draw_thrown_item(context, effect, assets, progress):
    item_id = THROWN_EFFECT_ITEMS[effect["kind"]]
    source = assets["act_three_consumable_belt_sprites"][item_id]
    bounds = source.get_bounding_rect()
    if not bounds.width or not bounds.height:
        return
    size = bounds.fit(pygame.Rect(0, 0, 24, 24)).size
    sprite = pygame.transform.scale(source.subsurface(bounds), size)
    sprite = pygame.transform.rotate(sprite, -round(progress * 540))
    start, end = _center(context, effect["origin"]), _center(context, effect["position"])
    center = item_arc_point(start, end, progress)
    ground = (round(start[0] + (end[0] - start[0]) * progress),
              round(start[1] + (end[1] - start[1]) * progress))
    shadow = pygame.Surface((40, 20), pygame.SRCALPHA)
    width = round(12 + abs(progress - 0.5) * 14)
    pygame.draw.ellipse(shadow, (8, 5, 8, 130), (20 - width // 2, 7, width, 6))
    context.view_surface.blit(shadow, (ground[0] - 20, ground[1] - 10))
    for index in range(5):
        trail_progress = max(0, progress - (index + 1) * 0.025)
        point = item_arc_point(start, end, trail_progress)
        wobble = round(math.sin(progress * 15 + index * 2) * 2)
        color = (205 - index * 19, 105 - index * 9, 43) if item_id == "fire_bomb" else (150 - index * 13, 126 - index * 11, 89)
        pygame.draw.circle(context.view_surface, color, (point[0] + wobble, point[1] - index), 1)
    context.view_surface.blit(sprite, sprite.get_rect(center=center))
