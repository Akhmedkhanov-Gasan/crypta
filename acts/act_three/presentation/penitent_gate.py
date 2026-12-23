import math

import pygame

from acts.act_three.penitent_gate import OVERLAY_LAYER, SLIDE_MS
from acts.act_three.presentation.tile_layers import _tile_for_gid, draw_tile_layers
from presentation.layout import ACT_THREE_TILE_SIZE


def _lift_progress(progress):
    if progress < 0.16:
        return 0.04 * progress / 0.16
    travel = (progress - 0.16) / 0.84
    return 0.04 + 0.96 * travel * travel * (3 - 2 * travel)


def draw_panel(context, now):
    gate = context.floor.penitent_gate
    if gate is None:
        return
    sealed = gate.get("phase") not in (None, "waiting", "complete") and gate["open"]
    if gate["opening_at"] is None and not sealed:
        return
    x, y = gate["position"]
    if not (context.first_column <= x < context.last_column
            and context.first_row <= y < context.last_row):
        return
    size = ACT_THREE_TILE_SIZE
    if sealed:
        destination = x * size - context.camera_x, y * size - context.camera_y
        for gid in gate.get("closed_panel_tiles", ()):
            tile = _tile_for_gid(context.tile_assets["tmx_tiles"], gid)
            if tile is not None:
                context.view_surface.blit(tile, destination)
        return
    progress = min(1, max(0, now - gate["opening_at"]) / SLIDE_MS)
    shift = round(size * _lift_progress(progress))
    screen_x = x * size - context.camera_x
    screen_y = y * size - context.camera_y
    if shift < size:
        source = pygame.Rect(0, shift, size, size - shift)
        for gid in gate.get("panel_tiles", ()):
            tile = _tile_for_gid(context.tile_assets["tmx_tiles"], gid)
            if tile is not None:
                context.view_surface.blit(tile, (screen_x, screen_y), source)
    shadow_height = min(shift, max(1, size // 10))
    if shadow_height:
        shadow = pygame.Surface((size, shadow_height), pygame.SRCALPHA)
        for row in range(shadow_height):
            alpha = round(100 * (1 - row / shadow_height) * (1 - progress))
            shadow.fill((10, 8, 7, alpha), (0, row, size, 1))
        context.view_surface.blit(shadow, (screen_x, screen_y + size - shift))

    for index in range(9):
        life = (progress - 0.12 - (index % 4) * 0.045) / 0.52
        if 0 < life < 1:
            radius = max(1, size // (40 if index % 3 else 27))
            puff = pygame.Surface((radius * 2 + 1, radius * 2 + 1), pygame.SRCALPHA)
            pygame.draw.circle(puff, (130, 114, 96, round(85 * (1 - life))), (radius, radius), radius)
            px = screen_x + size * (0.12 + (index * 37 % 77) / 100) + (index % 3 - 1) * size * life / 12
            py = screen_y + size * (0.7 + (index % 3) * 0.044 + life * life * 0.14)
            context.view_surface.blit(puff, (round(px), round(py)))


def draw_overlay(context):
    if OVERLAY_LAYER not in context.floor.tile_layers:
        return
    draw_tile_layers(
        context.view_surface, context.floor, context.tile_assets, (OVERLAY_LAYER,),
        context.first_column, context.first_row, context.last_column, context.last_row,
        context.camera_x, context.camera_y,
    )


def draw_draft(context, now):
    floor = context.floor
    gate = floor.penitent_gate
    if (not gate or not gate.get("draft_noticed") or gate.get("open") or gate.get("opening_at") is not None
            or gate["approach"] not in floor.visible_cells):
        return

    size = ACT_THREE_TILE_SIZE
    x, y = gate["approach"]
    bounds = pygame.Rect(round(x * size - context.camera_x), round(y * size - context.camera_y), size, size)
    if not context.view_surface.get_rect().colliderect(bounds):
        return
    draft = pygame.Surface(bounds.size, pygame.SRCALPHA)
    gust = .34 + .66 * (.5 + .5 * math.sin(now / 610)) ** 2
    for index in range(3):
        life = ((now + index * 490) % 1850) / 1850
        start = life * .78
        length = min(.24, .98 - start)
        alpha = round(43 * gust * math.sin(math.pi * life))
        points = [
            (round(size * (start + length * step / 7)),
             round(size * (.75 + .045 * index + .025 * math.sin(life * 7 + step / 4 + index))))
            for step in range(8)
        ]
        pygame.draw.lines(draft, (157, 162, 151, alpha), False, points)
    for index in range(13):
        life = ((now + index * 257) % 2300) / 2300
        progress = life * (.56 + (index % 5) * .085)
        height = .72 + (index % 4) * .043 + .055 * math.sin(index * 1.3 + life * 6) * life
        alpha = round((84 if index % 4 else 119) * gust * math.sin(math.pi * life))
        point = round(size * progress), round(size * height)
        pygame.draw.circle(draft, (179, 179, 159, alpha), point, 1 if index % 4 else 2)
    context.view_surface.blit(draft, bounds.topleft)
