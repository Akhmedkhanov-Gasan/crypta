import pygame

from acts.act_three.items.use import belt_item, consumable_area_cells, valid_consumable_target
from presentation.layout import ACT_THREE_TILE_SIZE
from acts.act_three.presentation.items.telegraphs import draw_consumable_telegraph, telegraph_color
from acts.act_three.presentation.items.throwables import THROWN_ITEMS, draw_throw_trajectory
from acts.act_three.presentation.items.ground_fire import draw_ground_fire
from acts.act_three.presentation.items.impulse import draw_impulse_targeting


def draw_consumable_cells(context, game_state, assets, current_time):
    tile_size = ACT_THREE_TILE_SIZE

    def tile_rect(cell):
        return pygame.Rect(
            cell[0] * tile_size - context.camera_x,
            cell[1] * tile_size - context.camera_y,
            tile_size,
            tile_size,
        )

    draw_ground_fire(context, assets, current_time)

    traps = context.floor.act_three_spring_traps.intersection(context.floor.visible_cells)
    if traps:
        sprite = assets["act_three_spring_trap_frames"]["open"]
        for cell in traps:
            context.view_surface.blit(sprite, tile_rect(cell))

    player = game_state.player
    state = player.act_three
    target = state.consumable_aim_target
    if state.consumable_aim_slot is None or target not in context.floor.visible_cells:
        return
    item_id = belt_item(player, state.consumable_aim_slot)
    valid = valid_consumable_target(game_state, item_id, target)
    if item_id == "scroll_of_arcane_impulse":
        draw_impulse_targeting(context, target, valid, current_time)
        return
    cells = consumable_area_cells(context.floor, item_id, target) if valid else (target,)
    draw_consumable_telegraph(context, cells, target, item_id, valid, current_time)
    if valid and item_id in THROWN_ITEMS:
        draw_throw_trajectory(
            context, (context.floor.player_column, context.floor.player_row), target,
            telegraph_color(item_id, valid),
        )
