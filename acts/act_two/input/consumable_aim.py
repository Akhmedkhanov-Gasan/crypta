import pygame

from acts.act_two.consumables import enemy_at_scroll_target, is_valid_fire_bomb_target
from application.directional_input import movement_direction_for_key
from logic import get_enemy_occupied_positions
from presentation.directional_focus import move_focus


def consumable_aiming(player):
    return player.act_two.fire_bomb_aiming or player.act_two.scroll_aiming_kind is not None


def _visible_enemy_cell(enemy, visible_cells):
    footprint = get_enemy_occupied_positions(enemy) & visible_cells
    center = enemy.column, enemy.row
    return center if center in footprint else min(footprint, default=None)


def _scroll_targets(game_state):
    floor = game_state.floor
    targets = []
    for enemy in floor.enemies:
        if enemy.health <= 0:
            continue
        cell = _visible_enemy_cell(enemy, floor.visible_cells)
        if cell is not None:
            targets.append(cell)
    return sorted(set(targets), key=lambda cell: (
        abs(cell[0] - floor.player_column) + abs(cell[1] - floor.player_row),
        cell,
    ))


def consumable_aim_target(game_state):
    floor = game_state.floor
    state = game_state.player.act_two
    selected = state.consumable_aim_target
    if state.fire_bomb_aiming:
        if is_valid_fire_bomb_target(game_state, selected):
            return selected
        origin = floor.player_column, floor.player_row
        if is_valid_fire_bomb_target(game_state, origin):
            return origin
        return min(
            (cell for cell in floor.visible_cells if is_valid_fire_bomb_target(game_state, cell)),
            key=lambda cell: (abs(cell[0] - origin[0]) + abs(cell[1] - origin[1]), cell),
            default=None,
        )
    if state.scroll_aiming_kind is not None:
        if enemy_at_scroll_target(game_state, selected) is not None:
            return selected
        return next(iter(_scroll_targets(game_state)), None)
    return None


def select_pointer_consumable_target(game_state, cell):
    state = game_state.player.act_two
    if state.fire_bomb_aiming and is_valid_fire_bomb_target(game_state, cell):
        state.consumable_aim_target = cell
    elif state.scroll_aiming_kind is not None:
        enemy = enemy_at_scroll_target(game_state, cell)
        if enemy is not None:
            state.consumable_aim_target = _visible_enemy_cell(enemy, game_state.floor.visible_cells)


def handle_consumable_aim_key(event, game_state):
    state = game_state.player.act_two
    if (
        not consumable_aiming(game_state.player)
        or getattr(event, "fire_bomb_target", None) is not None
        or getattr(event, "scroll_target", None) is not None
    ):
        return event
    if getattr(event, "automatic_movement", False) or getattr(event, "movement_direction", None) is not None:
        return None

    direction = movement_direction_for_key(event.key)
    if direction is None and event.key not in (
        pygame.K_TAB, pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER,
    ):
        return event

    current = consumable_aim_target(game_state)
    if current is None:
        return None
    if direction is not None:
        if state.fire_bomb_aiming:
            cell = current[0] + direction[0], current[1] + direction[1]
            if is_valid_fire_bomb_target(game_state, cell):
                state.consumable_aim_target = cell
        else:
            targets = _scroll_targets(game_state)
            rectangles = {cell: pygame.Rect(*cell, 1, 1) for cell in (*targets, current)}
            state.consumable_aim_target = move_focus(rectangles, current, direction)
        return None
    if event.key == pygame.K_TAB:
        if state.scroll_aiming_kind is not None and not getattr(event, "repeat", False):
            targets = _scroll_targets(game_state)
            enemy = enemy_at_scroll_target(game_state, current)
            footprint = get_enemy_occupied_positions(enemy)
            index = next((i for i, target in enumerate(targets) if target in footprint), 0)
            step = -1 if getattr(event, "mod", 0) & pygame.KMOD_SHIFT else 1
            state.consumable_aim_target = targets[(index + step) % len(targets)]
        return None
    if getattr(event, "repeat", False):
        return None
    if state.fire_bomb_aiming:
        return pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_UNKNOWN,
            fire_bomb_target=current, fire_bomb_slot=state.fire_bomb_aiming_slot,
        )
    return pygame.event.Event(
        pygame.KEYDOWN, key=pygame.K_UNKNOWN,
        scroll_target=current, scroll_slot=state.scroll_aiming_slot,
    )
