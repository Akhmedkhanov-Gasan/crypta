from functools import lru_cache
import math

import pygame

from acts.act_three.items.impulse import (
    IMPULSE_FLARE_MS,
    IMPULSE_FLIGHT_MS,
    IMPULSE_IMPACT_DELAY_MS,
    IMPULSE_SPARK_FLIGHT_MS,
    IMPULSE_WINDUP_MS,
    impulse_spark_candidates,
)
from acts.act_three.presentation.archer.arrows import draw_arrow_flight
from acts.act_three.presentation.berserker.effect_brushes import crescent, mist, polygon, spark
from acts.act_three.presentation.items.telegraphs import draw_consumable_telegraph
from presentation.item_flight import item_arc_point
from presentation.layout import ACT_THREE_TILE_SIZE


_FIRE = ((39, 14, 19), (156, 58, 27), (231, 151, 78))
_SCROLL = "scroll_of_arcane_impulse"


def _center(context, cell, height=0):
    return pygame.Vector2(
        (cell[0] + 0.5) * ACT_THREE_TILE_SIZE - context.camera_x,
        (cell[1] + 0.5) * ACT_THREE_TILE_SIZE - context.camera_y - height,
    )


@lru_cache(maxsize=32)
def _spark_marker(frame, danger):
    layer = pygame.Surface((ACT_THREE_TILE_SIZE, ACT_THREE_TILE_SIZE), pygame.SRCALPHA)
    color = (158, 60, 49) if danger else (144, 89, 53)
    alpha = round(65 + 20 * math.sin(frame * math.tau / 16))
    for index in range(4):
        angle = index * math.pi / 2 + 0.25
        points = [(round(32 + math.cos(angle + step * 0.12) * 12),
                   round(36 + math.sin(angle + step * 0.12) * 8)) for step in range(5)]
        pygame.draw.lines(layer, (*color, alpha), False, points, 1)
    for x, y in ((27, 34), (35, 37), (31, 40)):
        pygame.draw.rect(layer, (*color, alpha // 2), (x, y, 2, 1))
    return layer


def draw_impulse_targeting(context, target, valid, current_time):
    draw_consumable_telegraph(context, (target,), target, _SCROLL, valid, current_time)
    if not valid:
        return
    floor = context.floor
    frame = current_time // 110 % 16
    for cell in impulse_spark_candidates(floor, target):
        if cell not in floor.visible_cells:
            continue
        marker = _spark_marker(frame, cell == (floor.player_column, floor.player_row))
        position = (cell[0] * ACT_THREE_TILE_SIZE - context.camera_x,
                    cell[1] * ACT_THREE_TILE_SIZE - context.camera_y)
        context.view_surface.blit(marker, position)
    start = _center(context, (floor.player_column, floor.player_row))
    end = _center(context, target)
    direction = end - start
    distance = direction.length()
    if distance < 1:
        return
    direction /= distance
    normal = pygame.Vector2(-direction.y, direction.x)
    for index in range(max(1, round(distance / 16))):
        along = 16 + index * 16
        if along >= distance - 12:
            break
        first = start + direction * along
        last = start + direction * min(distance - 12, along + 7)
        pygame.draw.line(context.view_surface, (20, 11, 14), first, last, 3)
        pygame.draw.aaline(context.view_surface, (138, 70, 43), first, last)
    point = end - direction * 17
    arrow = (point - direction * 7 + normal * 4, point, point - direction * 7 - normal * 4)
    pygame.draw.lines(context.view_surface, (193, 111, 60), False,
                      [(round(value.x), round(value.y)) for value in arrow], 1)


def _draw_cast(surface, center, progress):
    layer = pygame.Surface((96, 96), pygame.SRCALPHA)
    strength = math.sin(progress * math.pi / 2)
    mist(layer, (48, 48), 19, _FIRE[0], strength * 0.9)
    mist(layer, (48, 48), 9, _FIRE[1], strength * 0.65)
    for index in range(3):
        crescent(layer, (48, 48), 11 + index * 3, progress * 2 + index * 2.1,
                 1.5, 2.5, strength * 0.8, _FIRE, flatten=0.7)
    surface.blit(layer, (round(center.x - 48), round(center.y - 48)))


def _draw_fire_arrow(surface, start, end, progress, current_time):
    direction = end - start
    if direction.length_squared() < 0.01:
        return
    direction = direction.normalize()
    normal = pygame.Vector2(-direction.y, direction.x)
    head = start.lerp(end, progress)
    layer = pygame.Surface((128, 128), pygame.SRCALPHA)

    def point(back, side=0):
        return (64 - direction.x * back + normal.x * side,
                64 - direction.y * back + normal.y * side)

    for stream in range(3):
        left, right = [], []
        reach = min(48 + stream * 7, (end - start).length() * progress + 12)
        for step in range(18):
            t = step / 17
            back = -4 + t * reach
            sway = math.sin(t * 7 - current_time / 70 + stream * 2.1) * (1 + t * 5)
            width = math.sin(math.pi * t) ** 0.7 * (4.5 - stream * 0.9) * (1 - t * 0.5)
            left.append(point(back, sway + width))
            right.append(point(back, sway - width))
        polygon(layer, left + right[::-1], (*_FIRE[1], 135 - stream * 20))
        if stream == 1:
            polygon(layer, left[:11] + right[:11][::-1], (*_FIRE[2], 155))
    for index in range(9):
        back = 11 + index * 5
        side = math.sin(current_time / 90 + index * 2.2) * (1 + index * 0.55)
        position = point(back, side)
        fade = (1 - index / 10) * min(1, progress * 5)
        mist(layer, position, 4 + index % 3, _FIRE[0], fade * 0.55)
        if index % 2:
            spark(layer, position, (-direction.x, -direction.y), _FIRE[2], fade * 0.65, 2)
    mist(layer, point(-4), 11, _FIRE[1], 0.5)
    surface.blit(layer, (round(head.x - 64), round(head.y - 64)))
    draw_arrow_flight(surface, start, end, progress)
    tip = head + direction * 11
    pygame.draw.aaline(surface, _FIRE[2], tip, head - direction * 3)


def _draw_flare(context, assets, cell, elapsed, size):
    if cell not in context.floor.visible_cells or not 0 <= elapsed < IMPULSE_FLARE_MS:
        return
    frames = assets["act_three_consumable_effect_frames"]["fire_impact"]
    frame = frames[min(len(frames) - 1, int(elapsed * len(frames) / IMPULSE_FLARE_MS))]
    sprite = pygame.transform.smoothscale(frame, (size, size))
    center = _center(context, cell, -12)
    context.view_surface.blit(sprite, sprite.get_rect(center=(round(center.x), round(center.y))))


def draw_impulse_effect(context, effect, assets, elapsed, current_time):
    start = _center(context, effect["origin"], 10)
    end = _center(context, effect["position"], 10)
    if elapsed < IMPULSE_WINDUP_MS:
        _draw_cast(context.view_surface, start, elapsed / IMPULSE_WINDUP_MS)
        return
    if elapsed < IMPULSE_IMPACT_DELAY_MS:
        _draw_fire_arrow(context.view_surface, start, end,
                         (elapsed - IMPULSE_WINDUP_MS) / IMPULSE_FLIGHT_MS, current_time)
        return
    impact_elapsed = elapsed - IMPULSE_IMPACT_DELAY_MS
    _draw_flare(context, assets, effect["position"], impact_elapsed, 44)
    target = effect.get("spark_target")
    if target is None or target not in context.floor.visible_cells:
        return
    if impact_elapsed < IMPULSE_SPARK_FLIGHT_MS:
        progress = impact_elapsed / IMPULSE_SPARK_FLIGHT_MS
        origin = _center(context, effect["position"], -12)
        destination = _center(context, target, -12)
        center = item_arc_point(origin, destination, progress)
        layer = pygame.Surface((48, 48), pygame.SRCALPHA)
        mist(layer, (24, 24), 8, _FIRE[1], 0.7)
        spark(layer, (24, 24), (0.3, -0.8), _FIRE[2], 0.95, 4)
        context.view_surface.blit(layer, (center[0] - 24, center[1] - 24))
    elif effect.get("spark_ignites"):
        _draw_flare(context, assets, target, impact_elapsed - IMPULSE_SPARK_FLIGHT_MS, 30)
