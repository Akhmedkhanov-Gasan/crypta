from acts.act_three.rune_master.state import RuneCard, RuneMenuState
from acts.act_three.rune_master.catalog import icon_paths
from game.rune_catalog import RUNES_BY_ID, runes_for_class
from game.combat_log import add_log_message
from systems.grid_geometry import can_reach_adjacent_cell


def pedestal_at(floor):
    return (floor.act_three_revisit or {}).get("pedestal")


def is_target(floor, target):
    pedestal = pedestal_at(floor)
    return pedestal is not None and (target == pedestal["position"] or target in pedestal["runes"])


def interact(game_state, target, now):
    pedestal = pedestal_at(game_state.floor)
    if pedestal is None or not is_target(game_state.floor, target):
        return False
    floor = game_state.floor
    if not can_reach_adjacent_cell(floor.map, (floor.player_column, floor.player_row), target,
                                  floor.barriers, target_must_be_walkable=False):
        return False
    if target in pedestal["runes"]:
        index = pedestal["runes"].index(target)
        if index not in pedestal["activated"]:
            pedestal["activated"].add(index)
            pedestal["activation_times"][index] = now
            if len(pedestal["activated"]) == 3:
                pedestal["awakened_at"] = now
            add_log_message(game_state.combat_log, f"A wall rune awakens. {3 - len(pedestal['activated'])} remain.", category="rune")
        return True
    player = game_state.player
    if pedestal["claimed"] or player.selected_rune_id is not None or player.act_two.bloody_pact_id == "broken_seal" or player.act_three.altar_pact_id == "shattered_seal":
        add_log_message(game_state.combat_log, "This blessing has already been spent.", category="rune")
        return True
    if len(pedestal["activated"]) != 3:
        add_log_message(game_state.combat_log, "Three sleeping marks still bind the pedestal.", category="rune")
        return True
    choices = tuple(RuneCard(rune.id, "e", rune.name, rune.description,
                            icon_paths(player.subclass, rune.id)) for rune in runes_for_class(player.player_class))
    if not choices:
        return True
    state = game_state.act_three
    state.revisit_rune_menu = True
    state.rune_menu = RuneMenuState(choices=choices, page="choices", pending_page="choices", started_at=now, opened_at=now)
    state.npc_dialog_position = pedestal["position"]
    state.npc_dialog_floor_index = game_state.floor_index
    state.npc_dialog_phase = "talk"
    state.sidebar_tab = "closed"
    game_state.player_attack_targets = []
    return True


def confirm(game_state, card, now):
    pedestal = pedestal_at(game_state.floor)
    rune = RUNES_BY_ID.get(card.id)
    player = game_state.player
    if pedestal is None or pedestal["claimed"] or len(pedestal["activated"]) != 3 or rune is None or rune.player_class != player.player_class:
        return False
    if player.selected_rune_id is not None or player.act_two.bloody_pact_id == "broken_seal" or player.act_three.altar_pact_id == "shattered_seal":
        return False
    if not can_reach_adjacent_cell(game_state.floor.map, (game_state.floor.player_column, game_state.floor.player_row),
                                  pedestal["position"], game_state.floor.barriers, target_must_be_walkable=False):
        return False
    player.selected_rune_id = rune.id
    player.ability_kill_charge = 0
    player.directional_ability_aiming = False
    pedestal["claimed"] = True
    pedestal["awakened_at"] = now
    add_log_message(game_state.combat_log, f"The hero binds {rune.name}.", category="rune")
    return True


def advance(game_state, now):
    data = game_state.floor.act_three_revisit
    if data is not None:
        corpse = data.get("boss_corpse")
        if corpse is not None and not data.get("corpse_spoken"):
            distance = abs(corpse[0] - game_state.floor.player_column) + abs(corpse[1] - game_state.floor.player_row)
            if distance <= 2 and corpse in game_state.floor.visible_cells:
                from acts.act_three.dialogue.runtime import queue_dialogue

                queue_dialogue(game_state, game_state.player.subclass or "hero", "Hmph... piece of shit.")
                data["corpse_spoken"] = True
    state = game_state.act_three
    if not state.revisit_rune_menu:
        return False
    if state.rune_menu is None or state.npc_dialog_floor_index != game_state.floor_index or game_state.player.health <= 0:
        from acts.act_three.npcs import close_npc_dialog

        close_npc_dialog(game_state, now)
        return True
    from acts.act_three.rune_master.runtime import advance_menu

    advance_menu(game_state, now)
    return True
