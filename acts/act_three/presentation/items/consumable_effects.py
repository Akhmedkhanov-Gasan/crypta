import math

import pygame

from presentation.layout import ACT_THREE_TILE_SIZE
from acts.act_three.presentation.items.throwables import (
    THROWN_EFFECT_ITEMS, THROW_FLIGHT_MS, draw_thrown_item,
)
from acts.act_three.presentation.items.stoneflesh import draw_stoneflesh_armor, draw_stoneflesh_burst


_DURATIONS = {
    "fire_impact": 560,
    "blast_charge": 560,
    "flash_bomb": 520,
    "spring_trap_closed": 900,
    "scroll_of_arcane_impulse": 650,
    "scroll_of_binding": 650,
    "ironblood_absorb": 650,
    "stoneflesh_absorb": 700,
}
_HEALING_COLORS = {
    "potion": (197, 67, 73),
    "healing_scroll": (224, 195, 122),
    "regeneration_draught": (103, 184, 117),
    "ironblood_tonic": (181, 88, 69),
}


def _cell_position(context, cell):
    return (
        cell[0] * ACT_THREE_TILE_SIZE - context.camera_x,
        cell[1] * ACT_THREE_TILE_SIZE - context.camera_y,
    )


def _healing(surface, position, color, progress):
    layer = pygame.Surface((96, 112), pygame.SRCALPHA)
    alpha = round(190 * (1 - progress))
    radius = round(20 + progress * 15)
    pygame.draw.ellipse(layer, (*color, alpha), (48 - radius, 80 - radius // 4, radius * 2, radius // 2), 2)
    for index in range(9):
        phase = index * 2.4
        x = round(48 + math.sin(phase + progress * 3) * (14 + index % 3 * 5))
        y = round(79 - progress * (35 + index % 4 * 9) - index % 3 * 7)
        pygame.draw.rect(layer, (*color, alpha), (x, y, 2, 4))
        if index % 3 == 0:
            pygame.draw.rect(layer, (*color, alpha), (x - 1, y + 1, 4, 2))
    surface.blit(layer, (position[0] - 16, position[1] - 24))


def _guard(surface, position, progress, broken=False):
    layer = pygame.Surface((96, 96), pygame.SRCALPHA)
    alpha = round(190 * (1 - progress))
    spread = progress * 17 if broken else 0
    for index in range(10):
        angle = index * math.tau / 10
        x = 48 + math.cos(angle) * (26 + spread)
        y = 48 + math.sin(angle) * (25 + spread)
        points = [(round(x), round(y - 6)), (round(x + 4), round(y)),
                  (round(x), round(y + 6)), (round(x - 4), round(y))]
        pygame.draw.polygon(layer, (122, 45, 38, alpha), points)
        pygame.draw.lines(layer, (208, 135, 91, alpha), True, points, 1)
    surface.blit(layer, (position[0] - 16, position[1] - 16))


def draw_player_consumable_status(surface, player, position, current_time):
    if player.health <= 0:
        return
    if player.act_three.regeneration_ticks > 0:
        _healing(surface, position, _HEALING_COLORS["regeneration_draught"], current_time % 1400 / 1400)
    if player.act_three.ironblood_guard:
        _guard(surface, position, 0.15 + math.sin(current_time / 180) * 0.05)
    if player.act_two.stoneflesh_hits > 0:
        draw_stoneflesh_armor(surface, position, player.act_two.stoneflesh_hits, current_time)


def _flash(context, effect, progress):
    tile_size = ACT_THREE_TILE_SIZE
    layer = pygame.Surface((tile_size * 3, tile_size * 3), pygame.SRCALPHA)
    center = tile_size * 3 // 2
    alpha = round(210 * (1 - progress) ** 2)
    radius = max(2, round(tile_size * 1.45 * progress))
    pygame.draw.circle(layer, (244, 222, 159, alpha // 2), (center, center), radius)
    pygame.draw.circle(layer, (255, 241, 193, alpha), (center, center), radius, 2)
    for index in range(12):
        angle = index * math.tau / 12
        start = (round(center + math.cos(angle) * radius * 0.45),
                 round(center + math.sin(angle) * radius * 0.45))
        end = (round(center + math.cos(angle) * radius),
               round(center + math.sin(angle) * radius))
        pygame.draw.line(layer, (255, 236, 174, alpha), start, end, 2)
    target = effect["position"]
    for cell in effect["cells"]:
        if cell not in context.floor.visible_cells:
            continue
        source = pygame.Rect((cell[0] - target[0] + 1) * tile_size,
                             (cell[1] - target[1] + 1) * tile_size, tile_size, tile_size)
        context.view_surface.blit(layer, _cell_position(context, cell), source)


def _arcane_impulse(context, effect, progress):
    start = _cell_position(context, effect["origin"])
    end = _cell_position(context, effect["position"])
    travel = min(1, progress / 0.45)
    center = (round(start[0] + (end[0] - start[0]) * travel + 32),
              round(start[1] + (end[1] - start[1]) * travel + 32))
    layer = pygame.Surface((80, 80), pygame.SRCALPHA)
    alpha = round(230 * (1 - max(0, progress - 0.45) / 0.55))
    radius = round(5 + max(0, progress - 0.45) * 42)
    pygame.draw.circle(layer, (124, 111, 218, alpha // 3), (40, 40), radius + 7)
    pygame.draw.circle(layer, (195, 184, 245, alpha), (40, 40), radius, 2)
    pygame.draw.circle(layer, (239, 227, 255, alpha), (40, 40), max(2, round(5 * (1 - progress))))
    context.view_surface.blit(layer, (center[0] - 40, center[1] - 40))


def draw_consumable_effects(context, game_state, assets, current_time, player_position):
    effects = game_state.act_three.consumable_effects
    effects[:] = [
        effect for effect in effects
        if effect["floor"] == game_state.floor_index
        and 0 <= current_time - effect["started_at"] < (
            _DURATIONS.get(effect["kind"], 1000)
            + (THROW_FLIGHT_MS if effect["kind"] in THROWN_EFFECT_ITEMS else 0)
        )
    ]
    for effect in effects:
        kind = effect["kind"]
        elapsed = current_time - effect["started_at"]
        visible_cells = tuple(cell for cell in effect["cells"] if cell in context.floor.visible_cells)
        if not visible_cells:
            continue
        if kind in THROWN_EFFECT_ITEMS:
            if elapsed < THROW_FLIGHT_MS:
                draw_thrown_item(context, effect, assets, elapsed / THROW_FLIGHT_MS)
                continue
            elapsed -= THROW_FLIGHT_MS
        progress = elapsed / _DURATIONS.get(kind, 1000)
        if kind in ("fire_impact", "blast_charge"):
            frames = assets["act_three_consumable_effect_frames"][kind]
            sprite = frames[min(len(frames) - 1, elapsed // 70)]
            for cell in visible_cells:
                context.view_surface.blit(sprite, _cell_position(context, cell))
        elif kind == "spring_trap_closed":
            sprite = assets["act_three_spring_trap_frames"]["closed"].copy()
            sprite.set_alpha(round(255 * min(1, (1 - progress) * 3)))
            context.view_surface.blit(sprite, _cell_position(context, effect["position"]))
        elif kind == "flash_bomb":
            _flash(context, effect, progress)
        elif kind == "scroll_of_arcane_impulse":
            _arcane_impulse(context, effect, progress)
        elif kind in _HEALING_COLORS:
            _healing(context.view_surface, player_position, _HEALING_COLORS[kind], progress)
        elif kind in ("ironblood_guard", "ironblood_absorb"):
            _guard(context.view_surface, player_position, progress, broken=kind == "ironblood_absorb")
        elif kind in ("scroll_of_stoneflesh", "stoneflesh_absorb"):
            draw_stoneflesh_burst(context.view_surface, player_position, progress, broken=kind == "stoneflesh_absorb")
        elif kind == "scroll_of_binding":
            position = _cell_position(context, effect["position"])
            _healing(context.view_surface, position, (169, 147, 106), progress)
