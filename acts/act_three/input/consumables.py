import pygame

from acts.act_two.controls import CONSUMABLE_KEYS
from application.directional_input import CHORD_MOVEMENT_KEYS, movement_direction_for_key, movement_direction_for_keys

from acts.act_three.items.use import TARGETED_ITEMS, belt_item, valid_consumable_target
from acts.act_three.presentation.hit_testing import get_act_three_cell_from_position
from acts.act_three.presentation.hud.layout import get_player_hud_layout
from acts.act_three.trader_catalog import TRADER_ITEMS
from logic import get_enemy_occupied_positions
from presentation.figma_ui import figma_rect


BELT_SLOTS_BY_KEY = {
    **CONSUMABLE_KEYS,
    **{key: index for index, key in enumerate((
        pygame.K_KP1, pygame.K_KP2, pygame.K_KP3,
        pygame.K_KP4, pygame.K_KP5, pygame.K_KP6,
    ))},
}


def _post_use(slot, target=None):
    pygame.event.post(pygame.event.Event(
        pygame.KEYDOWN, key=pygame.K_UNKNOWN, act_three_belt_slot=slot,
        act_three_belt_target=target,
    ))


def cancel_consumable_aim(player):
    state = player.act_three
    state.consumable_aim_slot = None
    state.consumable_aim_target = None
    state.consumable_aim_repeat_at = 0


def _initial_target(game_state, item_id):
    floor = game_state.floor
    origin = floor.player_column, floor.player_row
    direction = game_state.player.facing_direction
    forward = origin[0] + direction[0], origin[1] + direction[1]
    enemy_cells = {
        cell for enemy in floor.enemies if enemy.health > 0
        for cell in get_enemy_occupied_positions(enemy)
        if cell in floor.visible_cells and valid_consumable_target(game_state, item_id, cell)
    }
    if enemy_cells:
        return min(enemy_cells, key=lambda cell: (
            abs(cell[0] - origin[0]) + abs(cell[1] - origin[1]), cell[1], cell[0],
        ))
    if forward in floor.visible_cells and valid_consumable_target(game_state, item_id, forward):
        return forward
    targets = [cell for cell in floor.visible_cells if valid_consumable_target(game_state, item_id, cell)]
    if targets:
        return min(targets, key=lambda cell: (
            abs(cell[0] - forward[0]) + abs(cell[1] - forward[1]), cell[1], cell[0],
        ))
    return forward if forward in floor.visible_cells else origin


def activate_belt_slot(game_state, slot):
    player = game_state.player
    item_id = belt_item(player, slot)
    if item_id in TARGETED_ITEMS:
        player.act_three.consumable_aim_slot = slot
        player.act_three.consumable_aim_target = _initial_target(game_state, item_id)
        player.act_three.consumable_aim_repeat_at = pygame.time.get_ticks() + 240
    elif item_id in TRADER_ITEMS or item_id == "sealed_urn":
        cancel_consumable_aim(player)
        _post_use(slot)


def _move_aim(game_state, direction):
    floor = game_state.floor
    state = game_state.player.act_three
    origin = state.consumable_aim_target
    if origin is None:
        origin = floor.player_column, floor.player_row
    target = origin[0] + direction[0], origin[1] + direction[1]
    if (0 <= target[1] < len(floor.map) and 0 <= target[0] < len(floor.map[target[1]])
            and target in floor.visible_cells):
        state.consumable_aim_target = target


def _confirm_aim(game_state):
    player = game_state.player
    state = player.act_three
    if valid_consumable_target(game_state, belt_item(player, state.consumable_aim_slot), state.consumable_aim_target):
        _post_use(state.consumable_aim_slot, state.consumable_aim_target)


def handle_consumable_key(event, game_state):
    state = game_state.player.act_three
    if (state.consumable_aim_slot is None or getattr(event, "act_three_belt_slot", None) is not None
            or event.key == pygame.K_F11):
        return False
    if getattr(event, "automatic_movement", False):
        return True
    if event.key == pygame.K_ESCAPE:
        cancel_consumable_aim(game_state.player)
    elif event.key in CHORD_MOVEMENT_KEYS:
        _move_aim(game_state, movement_direction_for_key(event.key))
        state.consumable_aim_repeat_at = pygame.time.get_ticks() + 240
    elif event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
        if not getattr(event, "repeat", False):
            _confirm_aim(game_state)
    elif event.key in BELT_SLOTS_BY_KEY and not getattr(event, "mod", 0) & pygame.KMOD_SHIFT:
        if not getattr(event, "repeat", False):
            activate_belt_slot(game_state, BELT_SLOTS_BY_KEY[event.key])
    return True


def update_consumable_aim(game_state, current_time):
    state = game_state.player.act_three
    if state.consumable_aim_slot is None:
        return
    pressed = pygame.key.get_pressed()
    direction = movement_direction_for_keys(key for key in CHORD_MOVEMENT_KEYS if pressed[key])
    if direction == (0, 0):
        state.consumable_aim_repeat_at = 0
    elif state.consumable_aim_repeat_at <= 0:
        state.consumable_aim_repeat_at = current_time + 240
    elif current_time >= state.consumable_aim_repeat_at:
        _move_aim(game_state, direction)
        state.consumable_aim_repeat_at = current_time + 140


def handle_consumable_pointer(event, game_state, mouse_position, movement_available):
    player = game_state.player
    state = player.act_three
    slot = state.consumable_aim_slot
    if slot is not None:
        if event.type not in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            return False
        target = get_act_three_cell_from_position(game_state, mouse_position)
        if target in game_state.floor.visible_cells:
            state.consumable_aim_target = target
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 3:
                cancel_consumable_aim(player)
            elif event.button == 1 and valid_consumable_target(game_state, belt_item(player, slot), target):
                _confirm_aim(game_state)
        return True

    if (
        not movement_available
        or event.type != pygame.MOUSEBUTTONDOWN
        or event.button != 1
        or mouse_position is None
    ):
        return False
    slots = get_player_hud_layout(player)["down_bar"]["consumable_belt"]["slots"]
    for index, name in enumerate(sorted(slots)):
        if not figma_rect(slots[name]["hitbox"]).collidepoint(mouse_position):
            continue
        activate_belt_slot(game_state, index)
        return True
    return False
