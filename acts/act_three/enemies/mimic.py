import pygame

from acts.act_three.enemies.mimic_settings import (
    ATTACK_DAMAGE,
    ATTACK_ORDER,
    BITE,
    DEATH_DURATION_MS,
    HEAVY_ATTACKS,
    LUNGE,
    MIMIC_TYPE,
    is_awakening,
)
from game.combat_log import add_log_message
from systems.enemy_ai.common import move_toward_player, movement_is_ready, prepare_enemy_attack
from systems.grid_geometry import can_reach_adjacent_cell


_STEPS = ((0, -1), (0, 1), (-1, 0), (1, 0))


def attack_cells(floor, origin, target, mode, blockers):
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    distance = max(abs(dx), abs(dy))
    if not 1 <= distance <= (2 if mode == LUNGE else 1):
        return []
    if mode == BITE:
        if _can_strike_adjacent(floor, origin, target, blockers):
            return [target]
        return []

    if mode == LUNGE and dx and dy:
        return []
    if abs(dx) > abs(dy):
        step = (1 if dx > 0 else -1, 0)
    else:
        step = (0, 1 if dy > 0 else -1)
    first = origin[0] + step[0], origin[1] + step[1]
    if first in blockers or not can_reach_adjacent_cell(floor.map, origin, first, floor.barriers):
        return []
    if mode == LUNGE:
        next_cell = first[0] + step[0], first[1] + step[1]
        cells = [first]
        if next_cell not in blockers and can_reach_adjacent_cell(floor.map, first, next_cell, floor.barriers):
            cells.append(next_cell)
    else:
        shoulders = (
            (first[0] - step[1], first[1] + step[0]),
            (first[0] + step[1], first[1] - step[0]),
        )
        cells = [first, *(cell for cell in shoulders if _can_strike_adjacent(floor, origin, cell, blockers))]
    return cells if target in cells and len(cells) > 1 else []


def _can_strike_adjacent(floor, origin, target, blockers):
    if target in blockers or not can_reach_adjacent_cell(floor.map, origin, target, floor.barriers):
        return False
    if origin[0] != target[0] and origin[1] != target[1]:
        return (origin[0], target[1]) not in blockers and (target[0], origin[1]) not in blockers
    return True


def _has_escape(floor, target, cells, blocked):
    for dx, dy in _STEPS:
        escape = target[0] + dx, target[1] + dy
        if escape not in cells and escape not in blocked and can_reach_adjacent_cell(
            floor.map, target, escape, floor.barriers,
        ):
            return True
    return False


def _prepare_attack(game_state, enemy, occupied, blockers):
    floor = game_state.floor
    target = floor.player_column, floor.player_row
    origin = enemy.column, enemy.row
    previous = enemy.last_attack_mode
    start = (ATTACK_ORDER.index(previous) + 1) % len(ATTACK_ORDER) if previous in ATTACK_ORDER else 0
    for mode in ATTACK_ORDER[start:] + ATTACK_ORDER[:start]:
        cells = attack_cells(floor, origin, target, mode, blockers)
        if not cells:
            continue
        if mode in HEAVY_ATTACKS and not _has_escape(floor, target, cells, occupied | {origin}):
            continue
        enemy.last_attack_mode = mode
        enemy.prepared_attack_target = "hero"
        prepare_enemy_attack(game_state, enemy, cells, mode)
        return True
    return False


def take_mimic_turn(game_state, enemy, occupied, blockers, hazards):
    if not enemy.is_aggro or is_awakening(enemy, pygame.time.get_ticks()):
        return
    if BITE not in enemy.damage_by_mode:
        enemy.damage_by_mode = {**enemy.damage_by_mode, **ATTACK_DAMAGE}
    if _prepare_attack(game_state, enemy, occupied, blockers):
        return
    if movement_is_ready(enemy):
        move_toward_player(game_state, enemy, occupied, hazards)
        if enemy.health > 0:
            _prepare_attack(game_state, enemy, occupied, blockers)


def advance_mimic_loot(game_state, current_time):
    from acts.act_three.items.drops import drop_from_chest, place_ground_drop

    floor = game_state.floor
    corpses = {f"mimic:{enemy.name}": enemy for enemy in floor.enemies
               if enemy.type == MIMIC_TYPE and enemy.health <= 0 and not enemy.is_summoned}
    for chest in floor.chests:
        enemy = corpses.get(chest.appearance)
        if enemy is None:
            continue
        if enemy.death_animation_started_at < 0:
            enemy.death_animation_started_at = current_time
        if current_time - enemy.death_animation_started_at < DEATH_DURATION_MS:
            continue

        chest.column, chest.row = enemy.column, enemy.row
        drop_from_chest(floor, chest, current_time)
        place_ground_drop(floor, "monster_parts", (enemy.column, enemy.row), current_time, animate=True)
        chest.appearance = "mimic_defeated"
        add_log_message(game_state.combat_log, "The Mimic releases the treasure it swallowed.", category="loot")
