from copy import copy
from random import random, shuffle
from acts.act_three.enemies.balance import (
    LANTERN_WARDEN_ABILITY_RANGE,
    LANTERN_WARDEN_ATTACK_ORDER,
)

from acts.act_three.ai.pursuit import (
    _move_toward_player_with_footprint,
)
from game.state import EnemyBehaviorState
from game.combat_log import add_log_message
from acts.act_three.enemies.lantern_warden.second_phase import try_prepare_blast
from acts.act_three.enemies.lantern_warden.settings import WARDEN_BLAST_CHANCE, warden_is_enraged
from acts.act_three.enemies.lantern_warden.soul_procession import procession_targets
from acts.act_three.enemies.lantern_warden.strike_pattern import ragged_strike_cells, strike_distances
from logic import can_move_between, get_enemy_occupied_positions
from systems.enemy_ai.common import (
    move_toward_player,
    movement_is_ready,
    prepare_enemy_attack,
)


def _attack_targets(floor, enemy, position, blocking_positions):
    left = position[0] - (enemy.footprint_width - 1) // 2
    top = position[1] - (enemy.footprint_height - 1) // 2
    right = left + enemy.footprint_width - 1
    bottom = top + enemy.footprint_height - 1
    player = (floor.player_column, floor.player_row)

    if left <= player[0] <= right and player[1] == top - 1:
        pairs = [
            ((column, top), (column, top - 1))
            for column in range(left, right + 1)
        ]
    elif left <= player[0] <= right and player[1] == bottom + 1:
        pairs = [
            ((column, bottom), (column, bottom + 1))
            for column in range(left, right + 1)
        ]
    elif top <= player[1] <= bottom and player[0] == left - 1:
        pairs = [
            ((left, row), (left - 1, row))
            for row in range(top, bottom + 1)
        ]
    elif top <= player[1] <= bottom and player[0] == right + 1:
        pairs = [
            ((right, row), (right + 1, row))
            for row in range(top, bottom + 1)
        ]
    else:
        return []

    targets = [
        target
        for origin, target in pairs
        if (
            target not in blocking_positions
            and can_move_between(
                floor.map,
                origin[0],
                origin[1],
                target[0],
                target[1],
                floor.barriers,
            )
        )
    ]

    return targets if player in targets else []


def _ability_targets(floor, enemy, blocking_positions, distances):
    footprint = get_enemy_occupied_positions(enemy)
    px, py = floor.player_column, floor.player_row
    cx = enemy.column + (enemy.footprint_width - 1) / 2
    cy = enemy.row + (enemy.footprint_height - 1) / 2
    horizontal = abs(px - cx) > abs(py - cy)
    sign = 1 if (px - cx if horizontal else py - cy) >= 0 else -1
    patterns = {"lantern_sweep": [], "soul_lance": [], "cinder_nova": []}
    sweep_depth = 2 if warden_is_enraged(enemy) else 1
    for (x, y), distance in sorted(distances.items()):
        if distance == 0:
            continue
        forward = ((x - cx) if horizontal else (y - cy)) * sign
        sideways = abs((y - cy) if horizontal else (x - cx))
        if 0 < forward <= sweep_depth + 0.5 and distance <= sweep_depth and sideways <= 1.5:
            patterns["lantern_sweep"].append((x, y))
        if distance <= 1:
            patterns["cinder_nova"].append((x, y))
    dx, dy = (sign, 0) if horizontal else (0, sign)
    for origin in sorted(footprint):
        next_cell = (origin[0] + dx, origin[1] + dy)
        if next_cell in footprint:
            continue
        for step in range(1, LANTERN_WARDEN_ABILITY_RANGE + 1):
            target = (origin[0] + dx * step, origin[1] + dy * step)
            previous = (target[0] - dx, target[1] - dy)
            if target in blocking_positions or not can_move_between(floor.map, *previous, *target, floor.barriers):
                break
            patterns["soul_lance"].append(target)
    return patterns


def _try_prepare_ability(game_state, enemy, blocking_positions, occupied, *, advancing=False):
    floor, player = game_state.floor, game_state.player
    hero = floor.player_column, floor.player_row
    aim_cells = {hero}
    if player.summoner_familiar_active and player.summoner_familiar_position is not None:
        from acts.act_three.abilities.summoner_possession import possession_host

        host = possession_host(game_state)
        aim_cells.update(get_enemy_occupied_positions(host) if host is not None else (player.summoner_familiar_position,))
    spirit = player.act_three.summoner_manifestation
    if spirit is not None and spirit["health"] > 0 and spirit["floor"] == game_state.floor_index:
        aim_cells.add(tuple(spirit["position"]))
    footprint = get_enemy_occupied_positions(enemy)
    aim_cells = sorted(aim_cells, key=lambda cell: (
        cell != hero, min(abs(cell[0] - origin[0]) + abs(cell[1] - origin[1]) for origin in footprint), cell,
    ))
    order = LANTERN_WARDEN_ATTACK_ORDER
    if warden_is_enraged(enemy):
        order = ("lantern_sweep", "cinder_nova", "soul_lance")
    order = list(order)
    shuffle(order)
    order.sort(key=lambda mode: mode == enemy.last_attack_mode)
    distances = strike_distances(floor, enemy, blocking_positions, LANTERN_WARDEN_ABILITY_RANGE + 1)
    for aim in aim_cells:
        view = copy(floor)
        view.player_column, view.player_row = aim
        patterns = _ability_targets(view, enemy, blocking_positions, distances)
        if "soul_procession" in order:
            patterns["soul_procession"] = procession_targets(view, enemy, blocking_positions)
        if advancing and 0 < distances.get(aim, 0) and aim not in patterns["soul_lance"]:
            patterns["soul_lance"].append(aim)
        for mode in order:
            targets = patterns[mode]
            if aim not in targets:
                continue
            if mode != "soul_procession":
                targets = ragged_strike_cells(
                    floor, enemy, aim, targets, distances,
                    occupied | blocking_positions | floor.lantern_warden_soulfire.keys(),
                )
                if not targets:
                    continue
            enemy.prepared_attack_target = "hero"
            enemy.attack_effect_positions = ()
            enemy.last_attack_mode = mode
            prepare_enemy_attack(game_state, enemy, targets, mode)
            if mode == "soul_procession":
                add_log_message(game_state.combat_log, "Ghost lanterns converge on the crossing. Step aside!", category="warning")
            return True
    return False


def take_lantern_warden_turn(
    game_state,
    enemy,
    occupied_positions,
    attack_blocking_positions,
    hazard_costs,
):
    if not enemy.is_aggro:
        enemy.behavior_state = EnemyBehaviorState.IDLE
        return

    enemy.behavior_state = EnemyBehaviorState.CHASING

    encounter = game_state.floor.lantern_encounter
    if encounter is not None and encounter["enemy"] is enemy and enemy.movement_bounds is None:
        left, top, right, bottom = encounter["bounds"]
        enemy.movement_bounds = (left, top, right - 1, bottom - 1)

    enraged = warden_is_enraged(enemy)
    if enraged and not enemy.second_phase_announced:
        enemy.second_phase_announced = True
        add_log_message(
            game_state.combat_log, "The Lantern Warden's flame flares. It breaks into a furious hunt.",
            category="warning",
        )

    repositioning = enemy.lantern_warden_reposition_pending
    if (
        enraged
        and enemy.lantern_warden_blast_cooldown == 0
        and (enemy.lantern_warden_blast_count == 0 or random() < WARDEN_BLAST_CHANCE)
        and try_prepare_blast(game_state, enemy, occupied_positions | attack_blocking_positions)
    ):
        return

    floor = game_state.floor
    hero = (floor.player_column, floor.player_row)
    distance = min(abs(hero[0] - x) + abs(hero[1] - y) for x, y in get_enemy_occupied_positions(enemy))
    approach_first = not enraged and distance > 2
    if (
        not repositioning
        and not approach_first
        and _try_prepare_ability(game_state, enemy, attack_blocking_positions, occupied_positions)
    ):
        enemy.lantern_warden_reposition_pending = True
        return

    if enemy.is_immobile or not movement_is_ready(enemy):
        return

    origin = (enemy.column, enemy.row)

    def destination_test(position):
        if repositioning and position == origin:
            return False
        return bool(
            _attack_targets(
                floor,
                enemy,
                position,
                attack_blocking_positions,
            )
        )

    def movement_resolver(*args, **kwargs):
        return _move_toward_player_with_footprint(
            *args,
            **kwargs,
            destination_test=destination_test,
        )

    move_toward_player(
        game_state,
        enemy,
        occupied_positions | attack_blocking_positions,
        hazard_costs,
        movement_resolver=movement_resolver,
    )

    enemy.lantern_warden_reposition_pending = False
    if enemy.health <= 0:
        return
    if enraged and enemy.lantern_warden_blast_count == 0 and try_prepare_blast(
        game_state, enemy, occupied_positions | attack_blocking_positions
    ):
        return

    enemy.lantern_warden_reposition_pending = _try_prepare_ability(
        game_state, enemy, attack_blocking_positions, occupied_positions,
        advancing=(enemy.column, enemy.row) != origin,
    )
