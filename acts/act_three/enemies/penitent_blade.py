import pygame

from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState
from logic import can_move_between
from systems.enemy_ai.common import move_toward_player, movement_is_ready, prepare_enemy_attack


TYPE = "the_penitent_blade"


def _targets(floor, enemy, mode, blocked):
    origin = enemy.column, enemy.row
    dx = floor.player_column - enemy.column
    dy = floor.player_row - enemy.row
    direction = (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy >= 0 else -1)
    enemy.penitent_direction = {(-1, 0): "left", (1, 0): "right", (0, -1): "up", (0, 1): "down"}[direction]
    forward_x, forward_y = direction
    side_x, side_y = -forward_y, forward_x
    result = []
    reach = 3 if mode == "penitent_verdict" else 2 if mode == "penitent_combo" else 1
    for step in range(1, reach + 1):
        center = origin[0] + forward_x * step, origin[1] + forward_y * step
        previous = center[0] - forward_x, center[1] - forward_y
        if center in blocked or not can_move_between(floor.map, *previous, *center, floor.barriers):
            break
        result.append(center)
        if mode != "penitent_verdict":
            for side in (-1, 1):
                target = center[0] + side_x * side, center[1] + side_y * side
                if target not in blocked and can_move_between(floor.map, *center, *target, floor.barriers):
                    result.append(target)
    return result


def take_penitent_turn(game_state, enemy, occupied_positions, attack_blocking_positions, hazard_costs):
    enemy.is_aggro = True
    enemy.behavior_state = EnemyBehaviorState.CHASING
    if not enemy.second_phase_announced and enemy.health * 2 <= enemy.max_health:
        enemy.second_phase_announced = True
        enemy.phase_transition_started_at = pygame.time.get_ticks()
        add_log_message(game_state.combat_log, "The Penitent Blade lowers his guard. The air falls silent.", category="warning")
        return
    if enemy.penitent_recovery > 0:
        enemy.penitent_recovery -= 1
        return
    phase_two = enemy.second_phase_announced
    order = ("penitent_combo", "penitent_verdict", "penitent_cut") if phase_two else ("penitent_cut",)
    mode = order[enemy.penitent_actions % len(order)]
    floor = game_state.floor
    hero = floor.player_column, floor.player_row
    blinked = False
    if phase_two and enemy.penitent_actions % 3 == 1:
        origin = enemy.column, enemy.row
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            middle = origin[0] + dx, origin[1] + dy
            target = middle[0] + dx, middle[1] + dy
            if any(cell in occupied_positions or cell in attack_blocking_positions or cell == hero for cell in (middle, target)):
                continue
            if abs(target[0] - hero[0]) + abs(target[1] - hero[1]) >= abs(origin[0] - hero[0]) + abs(origin[1] - hero[1]):
                continue
            if not can_move_between(floor.map, *origin, *middle, floor.barriers) or not can_move_between(floor.map, *middle, *target, floor.barriers):
                continue
            enemy.column, enemy.row = target
            enemy.penitent_blink_started_at = pygame.time.get_ticks()
            blinked = True
            game_state.emit(GameEvent(type=GameEventType.MOVE, actor=enemy.name, origin=origin, destination=target))
            break
    targets = _targets(floor, enemy, mode, attack_blocking_positions)
    if hero not in targets and not blinked and movement_is_ready(enemy):
        move_toward_player(game_state, enemy, occupied_positions, hazard_costs)
        if enemy.health <= 0:
            return
        targets = _targets(floor, enemy, mode, attack_blocking_positions)
    if hero in targets:
        enemy.penitent_actions += 1
        enemy.last_attack_mode = mode
        enemy.prepared_attack_target = "hero"
        prepare_enemy_attack(game_state, enemy, targets, mode)


def note_attack(enemy, mode):
    enemy.penitent_recovery = 1
