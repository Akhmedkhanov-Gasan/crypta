from collections import deque

from acts.act_three.enemies.lantern_warden.settings import (
    WARDEN_BLAST,
    WARDEN_BLAST_COVER_DEPTH,
    WARDEN_BLAST_LIMIT,
    WARDEN_BLAST_TURNS,
    warden_is_enraged,
)
from game.combat_log import add_log_message
from logic import can_move_between, can_move_to, get_enemy_occupied_positions
from systems.enemy_ai.common import prepare_enemy_attack


WARDEN_BLAST_DAMAGE = ((90, 110), (3, 1))


def _ray_hits_column(origin, target, column):
    enter, leave = 0.0, 1.0
    for start, end, edge in zip(origin, target, column):
        delta = end - start
        if delta == 0:
            if not edge < start < edge + 1:
                return False
            continue
        first, last = sorted(((edge - start) / delta, (edge + 1 - start) / delta))
        enter, leave = max(enter, first), min(leave, last)
        if enter >= leave:
            return False
    return True


def blast_cells(floor, enemy, bounds, columns):
    footprint = get_enemy_occupied_positions(enemy)
    left, top, right, bottom = bounds
    origin = (enemy.column + enemy.footprint_width / 2, enemy.row + enemy.footprint_height / 2)
    danger, cover = [], []
    for y in range(top, bottom):
        for x in range(left, right):
            cell = (x, y)
            if cell in footprint or not can_move_to(floor.map, *cell):
                continue
            target = (x + 0.5, y + 0.5)
            sheltered = any(
                0 < max(abs(x - cx), abs(y - cy)) <= WARDEN_BLAST_COVER_DEPTH
                and _ray_hits_column(origin, target, (cx, cy))
                for cx, cy in columns
            )
            (cover if sheltered else danger).append(cell)
    return danger, cover


def escape_is_reachable(floor, start, cover, occupied, bounds, turns):
    distance = _cover_distance(floor, start, cover, occupied, bounds)
    return distance is not None and distance <= turns


def _cover_distance(floor, start, cover, occupied, bounds):
    visited = {start}
    frontier = deque([(start, 0)])
    barriers = set(floor.barriers)
    left, top, right, bottom = bounds
    while frontier:
        cell, distance = frontier.popleft()
        if cell in cover:
            return distance
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            target = (cell[0] + dx, cell[1] + dy)
            if target in visited or target in occupied:
                continue
            if not (left <= target[0] < right and top <= target[1] < bottom):
                continue
            if can_move_between(floor.map, *cell, *target, barriers):
                visited.add(target)
                frontier.append((target, distance + 1))
    return None


def try_prepare_blast(game_state, enemy, occupied):
    floor = game_state.floor
    encounter = floor.lantern_encounter
    if not warden_is_enraged(enemy) or encounter is None or encounter["enemy"] is not enemy:
        return False
    if enemy.lantern_warden_blast_cooldown > 0 or enemy.lantern_warden_blast_count >= WARDEN_BLAST_LIMIT:
        return False
    bounds = encounter["bounds"]
    columns = encounter.get("columns", ())
    if not columns:
        return False
    targets, cover = blast_cells(floor, enemy, bounds, columns)
    hero = (floor.player_column, floor.player_row)
    blocked = occupied | get_enemy_occupied_positions(enemy) | floor.lantern_warden_soulfire.keys()
    distance = _cover_distance(floor, hero, set(cover), blocked, bounds)
    if not targets or distance is None:
        return False
    if enemy.lantern_warden_blast_count > 0 and (hero not in targets or distance > WARDEN_BLAST_TURNS):
        return False

    enemy.damage_by_mode = {**enemy.damage_by_mode, WARDEN_BLAST: WARDEN_BLAST_DAMAGE}
    enemy.prepared_attack_target = "hero"
    enemy.attack_effect_positions = ()
    enemy.last_attack_mode = WARDEN_BLAST
    enemy.lantern_warden_reposition_pending = True
    enemy.lantern_warden_blast_cover = tuple(cover)
    if hero in targets:
        targets.remove(hero)
        targets.insert(0, hero)
    prepare_enemy_attack(game_state, enemy, targets, WARDEN_BLAST)
    enemy.lantern_warden_blast_charge_turns = max(WARDEN_BLAST_TURNS, distance)
    enemy.attack_windup_turns_remaining = enemy.lantern_warden_blast_charge_turns - 1
    add_log_message(
        game_state.combat_log,
        "The lantern is about to rupture. Take cover behind stone!",
        category="warning",
    )
    return True
