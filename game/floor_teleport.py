from collections import deque

import pygame

from game.floor_identity import tower_floor_number
from levels import FLOOR_CONFIGS
from systems.grid_geometry import can_reach_adjacent_cell


def available_floors(game_state):
    stage = game_state.floor.presentation_act
    if stage < 3:
        return {tower_floor_number(index): index for index, config in enumerate(FLOOR_CONFIGS) if config["act"] <= stage}
    from acts.act_three.revisit.generation import revisit_indices

    indices = revisit_indices()
    indices.extend(index for index, config in enumerate(FLOOR_CONFIGS)
                   if config["act"] == 3 and not config.get("continues_previous_floor"))
    return {tower_floor_number(index): index for index in indices}


def _arrival_position(floor, player):
    from logic import get_enemy_occupied_positions
    from acts.act_three.npcs import get_npc_cells
    from acts.act_three.abilities.summoner_targeting import totem_blocks_cell

    blocked = {cell for enemy in floor.enemies if enemy.health > 0 for cell in get_enemy_occupied_positions(enemy)}
    blocked.update((item.column, item.row) for item in floor.chests if not item.is_open)
    blocked.update((item.column, item.row) for item in floor.breakable_crates if not item.is_broken)
    blocked.update(floor.act_three_spring_traps)
    blocked.update((item.column, item.row) for item in floor.spike_traps)
    for npc in floor.act_three_npcs:
        blocked.update(get_npc_cells(npc))
    origin = floor.player_column, floor.player_row
    pending = deque([origin])
    visited = {origin}
    gate_walls = {passage.wall_position for passage in floor.passages}
    while pending:
        cell = pending.popleft()
        x, y = cell
        if not (0 <= y < len(floor.map) and 0 <= x < len(floor.map[y]) and floor.map[y][x] == "."):
            continue
        if cell not in blocked and cell not in gate_walls and not totem_blocks_cell(player, cell):
            return cell
        for neighbor in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if neighbor not in visited and neighbor not in blocked and can_reach_adjacent_cell(floor.map, cell, neighbor, floor.barriers):
                visited.add(neighbor)
                pending.append(neighbor)
    return None


def teleport_to_floor(game_state, parts, close_console):
    targets = available_floors(game_state)
    choices = ", ".join(str(number) for number in sorted(targets))
    if len(parts) == 1:
        return f"Usage: teleport_XX. Available tower floors: {choices}."
    if len(parts) != 2:
        return "Usage: teleport_XX"
    try:
        number = int(parts[1])
    except ValueError:
        return "Floor number must be a positive integer."
    if number not in targets:
        return f"Floor {number} is unavailable at this stage. Available floors: {choices}."
    from application.input_policy import gameplay_cutscene_active
    from acts.act_three.revisit.treasury import active as treasury_active

    if treasury_active(game_state.floor):
        return "Defeat the treasury guardians before teleporting."

    state = game_state.act_three
    if game_state.player.health <= 0 or game_state.game_won:
        return "Teleport is unavailable while the run is over."
    if (game_state.floor_transition_started_at >= 0 or gameplay_cutscene_active(game_state)
            or game_state.class_selection_open or game_state.subclass_selection_open
            or game_state.upgrade_screen_open or game_state.rune_selection_open or game_state.bloody_altar_open
            or state.npc_dialog_position is not None or state.npc_menu_from_console is not None
            or state.altar_menu_open or state.rune_menu is not None or game_state.player.act_three.mining is not None):
        return "Finish the current action, scene or interaction before teleporting."
    if game_state.floor.presentation_act == 3 and not game_state.player.subclass:
        return "Choose an Act III subclass first."
    index = targets[number]
    if index == game_state.floor_index:
        return f"You are already on floor {number}."
    from game.factories import create_floor_state, prepare_act_one_revisit_floors
    from acts.act_three.revisit.travel import prepare_floor, ensure_refuge_exit

    try:
        if game_state.floor.presentation_act == 2 and FLOOR_CONFIGS[index]["act"] == 1:
            prepare_act_one_revisit_floors(game_state)
        prepare_floor(game_state, index)
        floor = game_state.visited_floors.get(index)
        if floor is None:
            floor = create_floor_state(index, trial_subclass=game_state.player.subclass,
                                       spawn_quest_trader=index == game_state.act_two_trader_floor_index)
        if FLOOR_CONFIGS[index].get("hidden_passage_room"):
            ensure_refuge_exit(floor)
    except ValueError as error:
        return f"Could not prepare floor {number}: {error}"
    destination = _arrival_position(floor, game_state.player)
    if destination is None:
        return f"No safe arrival cell exists on floor {number}."
    floor.player_column, floor.player_row = destination
    game_state.visited_floors[index] = floor
    game_state.floor_transition_started_at = pygame.time.get_ticks()
    game_state.floor_transition_target_index = index
    game_state.floor_transition_target_passage_id = None
    game_state.floor_transition_swapped = False
    game_state.player_attack_targets = []
    game_state.clear_events()
    if close_console is not None:
        close_console()
    return f"Teleporting to tower floor {number}."
