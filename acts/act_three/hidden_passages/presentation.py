import math
from functools import lru_cache

import pygame

from acts.act_three.hidden_passages.assets import frame
from acts.act_three.abilities.catalog import SUBCLASS_DEFINITIONS
from acts.act_three.hidden_passages.world import all_passages
from acts.act_three.hidden_passages.catalog import (
    ENTER_MS, OPEN_MS, PRISONER_ENTER_MS, PRISONER_IDLE_MS, PRISONER_WALK_MS,
    RELEASE_MS, TRAVEL_MS, WALK_STEP_MS,
)
from presentation.layout import ACT_THREE_TILE_SIZE


def _position(context, cell):
    size = ACT_THREE_TILE_SIZE
    return round(cell[0] * size - context.camera_x), round(cell[1] * size - context.camera_y)


@lru_cache(maxsize=1)
def _opening_mask():
    mask = pygame.mask.from_surface(frame("wall", OPEN_MS, OPEN_MS))
    mask.invert()
    return mask.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(255, 255, 255, 0))


def draw_sigil(surface, center, radius, now, color=(133, 167, 158)):
    x, y = center
    pulse = .72 + .28 * math.sin(now / 680)
    ink = tuple(round(value * pulse) for value in color)
    width = max(1, round(radius / 7))
    points = ((x, y - radius), (x + radius * .65, y), (x, y + radius), (x - radius * .65, y))
    pygame.draw.lines(surface, ink, True, points, width)
    pygame.draw.line(surface, ink, (x, y - radius * 1.35), (x, y + radius * 1.35), width)
    pygame.draw.line(surface, ink, (x - radius * .9, y + radius * .45), (x + radius * .9, y - radius * .45), width)


def draw_wall(context, now):
    for passage in context.floor.act_three_hidden_passages:
        if passage.get("retired") and (passage["opened"] or passage["opening_at"] >= 0) and passage["wall"] in context.floor.explored_cells:
            size = ACT_THREE_TILE_SIZE
            position = _position(context, passage["wall"])
            context.view_surface.fill((2, 3, 4), (*position, size, size))
            context.view_surface.blit(frame("wall", 0, OPEN_MS), position)
    for passage in all_passages(context.floor):
        _draw_wall(context, passage, now)


def _draw_wall(context, passage, now):
    if not passage["revealed"]:
        return
    wall = passage["wall"]
    if wall not in context.floor.explored_cells:
        return
    size = ACT_THREE_TILE_SIZE
    position = _position(context, wall)
    elapsed = now - passage["opening_at"] if passage["opening_at"] >= 0 else 0
    elapsed = OPEN_MS if passage["opened"] else elapsed
    if passage["opened"] or passage["opening_at"] >= 0:
        context.view_surface.fill((2, 3, 4), (*position, size, size))
        context.view_surface.blit(frame("wall", elapsed, OPEN_MS), position)
    if passage["opening_at"] >= 0 and 0 <= elapsed < OPEN_MS:
        for index in range(9):
            progress = (elapsed / OPEN_MS + index / 11) % 1
            x = position[0] + size * (.33 + .32 * math.sin(index * 7.1))
            y = position[1] + size * (.18 + .8 * progress)
            shade = round(82 * (1 - progress))
            pygame.draw.rect(context.view_surface, (shade, shade, max(0, shade - 9)), (round(x), round(y), max(1, size // 40), max(1, size // 35)))


def draw_wall_marks(context, now):
    size = ACT_THREE_TILE_SIZE
    for passage in all_passages(context.floor):
        wall = passage["wall"]
        if not passage["revealed"] or wall not in context.floor.visible_cells:
            continue
        position = _position(context, wall)
        if passage["opened"]:
            draw_sigil(context.view_surface, (position[0] + size * .52, position[1] + size * .55), size * .075, now, (96, 124, 115))
        elif passage["opening_at"] < 0:
            layer = pygame.Surface((size, size), pygame.SRCALPHA)
            glow = 22 + round(12 * math.sin(now / 680))
            for radius, alpha in ((size * .28, glow // 3), (size * .18, glow)):
                pygame.draw.circle(layer, (107, 155, 143, alpha), (size // 2, size // 2), round(radius))
            draw_sigil(layer, (size // 2, size // 2), size * .11, now)
            context.view_surface.blit(layer, position)


def draw_guide(context, game_state, assets, now):
    if game_state.act_three.passage_prisoner_departed:
        return
    journey = game_state.act_three.passage_journey
    passage = context.floor.act_three_hidden_passage
    if passage is None:
        return
    cell = passage.get("guide")
    sprite = None
    if journey is not None and journey["phase"] not in ("follow", "travel", "arrival", "arriving", "discover"):
        phase, elapsed = journey["phase"], journey["elapsed"]
        cell = journey["position"]
        if phase == "release":
            from acts.act_three.presentation.bosses.confessor.assets import frame as boss_frame

            sprite = boss_frame(assets, "prisoner_release", elapsed, RELEASE_MS, loop=False)
        elif phase == "walking":
            path = journey["path"]
            progress = elapsed / WALK_STEP_MS
            index = min(len(path) - 1, int(progress))
            next_cell = path[min(index + 1, len(path) - 1)]
            amount = min(1.0, progress - index)
            cell = tuple(path[index][axis] + (next_cell[axis] - path[index][axis]) * amount for axis in (0, 1))
            sprite = frame("walk_up", elapsed, PRISONER_WALK_MS, loop=True)
        elif phase == "entering":
            cell = passage["wall"]
            sprite = frame("enter_passage", elapsed, PRISONER_ENTER_MS)
        elif phase == "opening":
            sprite = frame("walk_up", 0, PRISONER_WALK_MS)
        else:
            sprite = frame("idle_down", now, PRISONER_IDLE_MS, loop=True)
    if cell is None:
        return
    if sprite is None:
        sprite = frame("idle_down", now, PRISONER_IDLE_MS, loop=True)
    context.view_surface.blit(sprite, _position(context, cell))


def player_entry(context, game_state, sprite, position):
    journey = game_state.act_three.passage_journey
    if journey is None or journey["phase"] != "travel":
        return sprite, position
    elapsed = journey["elapsed"]
    wall = journey["wall"]
    if game_state.player.subclass in SUBCLASS_DEFINITIONS:
        return frame(game_state.player.subclass, elapsed, ENTER_MS), _position(context, wall)
    size = ACT_THREE_TILE_SIZE
    progress = min(1.0, elapsed / ENTER_MS)
    result = sprite.copy()
    offset = round(size * (1 - progress * .8))
    mask = pygame.Surface(result.get_size(), pygame.SRCALPHA)
    mask.fill((255, 255, 255, 255))
    mask.blit(_opening_mask(), (0, -offset), special_flags=pygame.BLEND_RGBA_MULT)
    result.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    result.set_alpha(round(255 * max(0, 1 - progress * 1.2)))
    return result, _position(context, (wall[0], wall[1] + 1 - progress * .8))


def draw_travel_fade(screen, game_state):
    journey = game_state.act_three.passage_journey
    if journey is None or journey["phase"] not in ("travel", "arrival", "arriving"):
        return
    if journey["phase"] == "travel":
        progress = max(0, min(1, (journey["elapsed"] - TRAVEL_MS * .6) / (TRAVEL_MS * .4)))
    else:
        progress = max(0, 1 - journey["elapsed"] / 400)
    if progress:
        layer = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        layer.fill((0, 0, 0, round(255 * progress)))
        screen.blit(layer, (0, 0))
