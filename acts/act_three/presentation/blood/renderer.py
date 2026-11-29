import math

import pygame

from acts.act_three.presentation.blood.art import draw_spray, ground_texture
from acts.act_three.presentation.blood.state import floor_blood
from logic import can_move_to
from presentation.layout import ACT_THREE_TILE_SIZE, ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y, ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_HEIGHT


def _decal_sprite(decal, current_time):
    age = current_time - decal.started_at
    if age < 0:
        return None
    size = max(8, round(ACT_THREE_TILE_SIZE * decal.scale))
    sprite = ground_texture(decal.kind, decal.variant, size, decal.rotation).copy()
    if decal.kind == "pool":
        progress = min(1, age / 1400)
        growth = 0.3 + (1 - (1 - progress) ** 3) * 0.7
        extent = max(4, round(size * growth))
        sprite = pygame.transform.smoothscale(sprite, (extent, extent))
        opacity = round(170 + 65 * progress)
    else:
        opacity = round(200 + 40 * min(1, age / 140))
    dryness = min(1, max(0, age - 2500) / 25000)
    shade = round(255 - dryness * 75)
    sprite.fill((shade, shade, shade, 255), special_flags=pygame.BLEND_RGBA_MULT)
    sprite.set_alpha(opacity)
    return sprite


def _floor_blit(surface, floor, sprite, center, camera_x, camera_y):
    rectangle = sprite.get_rect(center=(round(center[0]), round(center[1])))
    previous_clip = surface.get_clip()
    if not rectangle.colliderect(previous_clip):
        return
    tile = ACT_THREE_TILE_SIZE
    first_column = math.floor((rectangle.left + camera_x) / tile)
    last_column = math.floor((rectangle.right - 1 + camera_x) / tile)
    first_row = math.floor((rectangle.top + camera_y) / tile)
    last_row = math.floor((rectangle.bottom - 1 + camera_y) / tile)
    try:
        for row in range(first_row, last_row + 1):
            for column in range(first_column, last_column + 1):
                if not can_move_to(floor.map, column, row):
                    continue
                if (column, row) not in floor.visible_cells:
                    continue
                cell_clip = pygame.Rect(round(column * tile - camera_x), round(row * tile - camera_y), tile, tile)
                surface.set_clip(previous_clip.clip(cell_clip))
                surface.blit(sprite, rectangle)
    finally:
        surface.set_clip(previous_clip)


def draw_blood_ground(context, game_state, current_time, *, hide_player=False):
    visuals = floor_blood(game_state)
    tile = ACT_THREE_TILE_SIZE
    for decal in visuals.decals:
        if hide_player and decal.owner == "hero":
            continue
        world_x = (decal.cell[0] + decal.offset[0]) * tile
        world_y = (decal.cell[1] + decal.offset[1]) * tile
        extent = tile * decal.scale
        if not context.view_surface.get_rect().colliderect((world_x - context.camera_x - extent / 2,
                                                           world_y - context.camera_y - extent / 2, extent, extent)):
            continue
        sprite = _decal_sprite(decal, current_time)
        if sprite is not None:
            _floor_blit(context.view_surface, context.floor, sprite,
                        (world_x - context.camera_x, world_y - context.camera_y), context.camera_x, context.camera_y)


def draw_blood_sprays(context, game_state, current_time, *, hide_player=False):
    visuals = floor_blood(game_state)
    visuals.sprays[:] = [spray for spray in visuals.sprays if current_time - spray.started_at < 650]
    tile = ACT_THREE_TILE_SIZE
    for spray in visuals.sprays:
        if hide_player and spray.owner == "hero":
            continue
        if spray.cell not in context.floor.visible_cells:
            continue
        center = ((spray.cell[0] + spray.offset[0]) * tile - context.camera_x,
                  (spray.cell[1] + spray.offset[1]) * tile - context.camera_y)
        if not context.view_surface.get_rect().inflate(tile * 2, tile * 2).collidepoint(center):
            continue
        draw_spray(context.view_surface, center, spray.direction, spray.variant,
                   current_time - spray.started_at, spray.scale, tile)


def draw_death_blood(screen, game_state, scene, elapsed, *, foreground=False):
    visuals = floor_blood(game_state)
    now = scene["frozen_at"] + elapsed
    tile = ACT_THREE_TILE_SIZE
    previous_clip = screen.get_clip()
    view = pygame.Rect(ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y, ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_HEIGHT)
    screen.set_clip(previous_clip.clip(view))
    try:
        if not foreground:
            for decal in visuals.decals:
                if decal.owner != "hero":
                    continue
                sprite = _decal_sprite(decal, now)
                if sprite is not None:
                    center = (view.x + scene["player_position"][0] + decal.offset[0] * tile,
                              view.y + scene["player_position"][1] + decal.offset[1] * tile)
                    _floor_blit(screen, game_state.floor, sprite, center,
                                scene["camera"][0] - view.x, scene["camera"][1] - view.y)
        else:
            for spray in visuals.sprays:
                if spray.owner != "hero":
                    continue
                center = ((spray.cell[0] + spray.offset[0]) * tile - scene["camera"][0] + view.x,
                          (spray.cell[1] + spray.offset[1]) * tile - scene["camera"][1] + view.y)
                draw_spray(screen, center, spray.direction, spray.variant, now - spray.started_at, spray.scale, tile)
    finally:
        screen.set_clip(previous_clip)
