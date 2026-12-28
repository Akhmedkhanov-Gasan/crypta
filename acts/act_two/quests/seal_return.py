from acts.act_two.consumables import GUILD_SEAL, get_act_two_consumable_slots
from acts.act_two.state import TreasuryTrialPhase
from game.combat_log import add_log_message
from logic import get_enemy_occupied_positions
from systems.grid_geometry import can_reach_adjacent_cell


def _trader_destination(game_state):
    quest = game_state.act_two_quests.trader_seal
    if quest.trader_floor_index is not None and quest.trader_position is not None:
        return quest.trader_floor_index, quest.trader_position

    floors = {**game_state.visited_floors, game_state.floor_index: game_state.floor}
    for attribute in ("quest_trader", "trader"):
        for index, floor in floors.items():
            trader = getattr(floor, attribute)
            if floor.presentation_act == 2 and trader is not None:
                return index, (trader.column, trader.row)
    return None


def _arrival_cell(floor, trader_position):
    occupied = {
        cell
        for enemy in floor.enemies if enemy.health > 0
        for cell in get_enemy_occupied_positions(enemy)
    }
    occupied.update((chest.column, chest.row) for chest in floor.chests if not chest.is_open)
    occupied.update((crate.column, crate.row) for crate in floor.breakable_crates if not crate.is_broken)
    occupied.update((trap.column, trap.row) for trap in floor.spike_traps)
    occupied.update(passage.trigger_position for passage in floor.passages)
    occupied.add((floor.stairs_column, floor.stairs_row))
    x, y = trader_position
    neighbors = ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
    saved_cell = (floor.player_column, floor.player_row)
    for cell in sorted(neighbors, key=lambda cell: cell != saved_cell):
        if cell not in occupied and can_reach_adjacent_cell(
            floor.map, trader_position, cell, floor.barriers,
        ):
            return cell
    return None


def seal_return_available(game_state):
    quest = game_state.act_two_quests.trader_seal
    return (
        game_state.floor.presentation_act == 2
        and game_state.player.subclass is None
        and not quest.act_three_reached
        and not quest.return_teleport_used
        and not quest.completed
        and GUILD_SEAL in get_act_two_consumable_slots(game_state.player)
    )


def return_to_trader(game_state, current_time):
    quest = game_state.act_two_quests.trader_seal
    quest.return_prompt_open = False
    if (
        not seal_return_available(game_state)
        or game_state.player.health <= 0
        or game_state.floor_transition_started_at >= 0
    ):
        return

    treasury = game_state.floor.treasury_room
    destination = _trader_destination(game_state)
    if treasury is not None and treasury.phase is TreasuryTrialPhase.ACTIVE:
        message = "Finish the treasury trial before returning to the trader."
    elif destination is None:
        message = "You have yet to find the trader. Keep the seal for now."
    else:
        index, trader_position = destination
        floor = game_state.floor if index == game_state.floor_index else game_state.visited_floors.get(index)
        arrival = _arrival_cell(floor, trader_position) if floor is not None and floor.presentation_act == 2 else None
        if arrival is not None:
            if floor is game_state.floor and arrival == (floor.player_column, floor.player_row):
                add_log_message(game_state.combat_log, "The trader is right beside you.", category="quest")
                return
            game_state.floor_transition_started_at = current_time
            quest.return_teleport_used = True
            game_state.floor_transition_target_index = index
            game_state.floor_transition_target_passage_id = None
            game_state.floor_transition_target_cell = arrival
            game_state.floor_transition_swapped = False
            game_state.player_attack_targets = []
            return
        message = "There is no safe place to arrive beside the trader."
    add_log_message(game_state.combat_log, message, category="warning")
