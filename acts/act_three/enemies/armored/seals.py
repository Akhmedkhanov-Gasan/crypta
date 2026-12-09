from game.events import GameEvent, GameEventType
from logic import can_move_to, get_enemy_occupied_positions, has_line_of_sight
from systems.grid_geometry import can_reach_adjacent_cell


CARDINALS = ((0, -1), (1, 0), (0, 1), (-1, 0))


def _occupied(game_state):
    floor = game_state.floor
    cells = {(floor.player_column, floor.player_row), (floor.stairs_column, floor.stairs_row)}
    cells.update(cell for enemy in floor.enemies if enemy.health > 0 for cell in get_enemy_occupied_positions(enemy))
    cells.update((item.column, item.row) for item in floor.chests if not item.is_open)
    cells.update((item.column, item.row) for item in floor.breakable_crates if not item.is_broken)
    cells.update(floor.trial_safe_cells)
    cells.update(passage.trigger_position for passage in floor.passages)
    if game_state.player.summoner_familiar_active and game_state.player.summoner_familiar_position is not None:
        cells.add(tuple(game_state.player.summoner_familiar_position))
    spirit = game_state.player.act_three.summoner_manifestation
    if spirit is not None and spirit["health"] > 0 and spirit["floor"] == game_state.floor_index:
        cells.add(tuple(spirit["position"]))
    from acts.act_three.npcs import get_npc_cells

    for npc in floor.act_three_npcs:
        cells.update(get_npc_cells(npc))
    return cells


def _edges(cells):
    return {tuple(sorted((cell, (cell[0] + dx, cell[1] + dy))))
            for cell in cells for dx, dy in CARDINALS}


def _leaves_escape(game_state, cells):
    floor = game_state.floor
    origin = floor.player_column, floor.player_row
    occupied = _occupied(game_state)
    threats = {cell for enemy in floor.enemies if enemy.health > 0
               for cell in enemy.attack_targets if enemy.prepared_attack_mode != "iron_seal"}
    from acts.act_three.enemies.brute_aftershocks import warning_cells

    threats.update(warning_cells(floor))
    barriers = floor.barriers | _edges(cells)
    return any(
        (target := (origin[0] + dx, origin[1] + dy)) not in occupied | threats
        and can_reach_adjacent_cell(floor.map, origin, target, barriers)
        for dx, dy in CARDINALS
    )


def seal_targets(game_state, enemy):
    floor = game_state.floor
    if floor.act_three_seals:
        return []
    occupied = _occupied(game_state)
    player = floor.player_column, floor.player_row
    directions = sorted(CARDINALS, key=lambda direction:
                        (player[0] + direction[0] - enemy.column) ** 2
                        + (player[1] + direction[1] - enemy.row) ** 2)
    for distance in (1, 2):
        for dx, dy in directions:
            center = player[0] + dx * distance, player[1] + dy * distance
            cells = [(center[0] - dy * offset, center[1] + dx * offset) for offset in (-1, 0, 1)]
            if all(cell not in occupied and can_move_to(floor.map, *cell)
                   and has_line_of_sight(floor.map, enemy.column, enemy.row, *cell, barriers=floor.barriers)
                   for cell in cells) and _leaves_escape(game_state, cells):
                return cells
    return []


def activate_seals(game_state, enemy, cells):
    floor = game_state.floor
    if floor.act_three_seals or len(cells) != 3 or any(cell in _occupied(game_state) for cell in cells):
        return
    if not _leaves_escape(game_state, cells):
        return
    edges = _edges(cells) - floor.barriers
    floor.barriers.update(edges)
    floor.act_three_seals.append({"caster": enemy, "cells": tuple(cells), "edges": edges, "turns": 3})
    game_state.emit(GameEvent(type=GameEventType.ENVIRONMENT, actor=enemy.name,
                              positions=tuple(cells), data={"kind": "iron_seal"}))


def release_caster_seals(floor, enemy):
    for seal in tuple(floor.act_three_seals):
        if seal["caster"] is enemy:
            floor.barriers.difference_update(seal["edges"])
            floor.act_three_seals.remove(seal)


def advance_seals(floor, *, tick=False):
    for seal in tuple(floor.act_three_seals):
        if tick:
            seal["turns"] -= 1
        displaced_inside = (floor.player_column, floor.player_row) in seal["cells"]
        if seal["turns"] <= 0 or seal["caster"].health <= 0 or displaced_inside:
            release_caster_seals(floor, seal["caster"])
