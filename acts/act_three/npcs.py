from systems.grid_geometry import can_reach_adjacent_cell
from acts.act_three.npc_dialogue import get_npc_dialogue


NPC_FOOTPRINTS = {
    "blacksmith": (2, 1),
    "trader": (2, 1),
    "rune_master": (2, 1),
}
NPC_ANIMATIONS = {
    "blacksmith": ("work_down", "talk_start_down", "talk_idle_down"),
    "trader": ("idle_down",),
    "rune_master": ("idle_down",),
}
NPC_FRAME_COUNT = 8
NPC_TRANSITION_FRAME_MS = 90
NPC_LOOP_FRAME_MS = 150
NPC_TRANSITION_MS = NPC_FRAME_COUNT * NPC_TRANSITION_FRAME_MS


def get_npc_cells(npc):
    column, row = npc["position"]
    width, height = NPC_FOOTPRINTS[npc["type"]]
    return {
        (column + dx, row + dy)
        for dy in range(height)
        for dx in range(width)
    }


def get_npc_at(floor, position):
    return next(
        (
            npc
            for npc in floor.act_three_npcs
            if position in get_npc_cells(npc)
        ),
        None,
    )


def open_npc_dialog(game_state, npc, current_time):
    state = game_state.act_three
    floor = game_state.floor
    if (
        state.npc_dialog_position is not None
        or state.npc_menu_from_console is not None
        or game_state.player.health <= 0
        or game_state.game_won
    ):
        return False

    cells = get_npc_cells(npc)
    origin = (floor.player_column, floor.player_row)
    if not cells.intersection(floor.visible_cells):
        return False
    if not any(
        can_reach_adjacent_cell(
            floor.map,
            origin,
            target,
            floor.barriers,
            target_must_be_walkable=False,
        )
        for target in cells
    ):
        return False

    state.npc_dialog_position = npc["position"]
    state.npc_dialog_floor_index = game_state.floor_index
    state.npc_dialog_phase = "opening"
    state.npc_dialog_started_at = current_time
    state.npc_dialog_line_index = 0
    if npc["type"] == "rune_master":
        state.npc_dialog_phase = "talk"
    if npc["type"] == "blacksmith" and game_state.player.act_three.inventory_unlocked:
        game_state.player.act_three.blacksmith_quest["met"] = True
    state.blacksmith_forge_open = (
        npc["type"] == "blacksmith" and game_state.player.act_three.inventory_unlocked
        and game_state.player.act_three.blacksmith_quest.get("completed", False)
    )
    from acts.act_three.bloody_altar.catalog import services_are_blocked

    if services_are_blocked(game_state.player):
        state.blacksmith_forge_open = False
    state.trader_slot_presses.clear()
    state.trader_focus = None
    if npc["type"] == "trader" and game_state.player.act_three.inventory_unlocked and not services_are_blocked(game_state.player):
        from acts.act_three.quests.trader_seal import has_guild_seal

        if game_state.act_two_quests.trader_seal.completed or not has_guild_seal(game_state.player):
            state.trader_tab = "healing"
    return True


def close_npc_dialog(game_state, current_time):
    state = game_state.act_three
    state.revisit_rune_menu = False
    if state.npc_menu_from_console is not None:
        state.npc_menu_from_console = None
        state.trader_tab = None
        state.trader_focus = None
        state.trader_slot_presses.clear()
        state.rune_menu = None
        state.blacksmith_forge_open = False
        state.npc_dialog_position = None
        state.npc_dialog_floor_index = -1
        state.npc_dialog_phase = "closed"
        state.npc_dialog_started_at = 0
        return
    if state.rune_menu is not None:
        state.rune_menu = None
        state.npc_dialog_position = None
        state.npc_dialog_floor_index = -1
        state.npc_dialog_phase = "closed"
        state.npc_dialog_started_at = 0
        return
    if state.npc_dialog_phase not in ("opening", "talk"):
        return

    state.trader_tab = None
    state.blacksmith_forge_open = False
    state.npc_dialog_position = None
    state.npc_dialog_floor_index = -1
    state.npc_dialog_phase = "closed"
    state.npc_dialog_started_at = 0


def continue_npc_dialog(game_state, current_time):
    state = game_state.act_three
    if state.rune_menu is not None:
        return
    if state.npc_dialog_phase not in ("opening", "talk"):
        return
    npc = get_npc_at(game_state.floor, state.npc_dialog_position)
    if npc is None:
        return
    lines = get_npc_dialogue(game_state, npc)
    if state.npc_dialog_line_index + 1 < len(lines):
        state.npc_dialog_line_index += 1
        return
    state.npc_conversations_completed.add(npc["type"])
    from acts.act_three.bloody_altar.catalog import services_are_blocked

    if services_are_blocked(game_state.player):
        close_npc_dialog(game_state, current_time)
        return
    if npc["type"] == "rune_master":
        from acts.act_three.quests.rune_master import finish_rune_master_dialogue

        if finish_rune_master_dialogue(game_state, current_time):
            return
    if npc["type"] == "trader":
        from acts.act_three.quests.trader import finish_trader_dialogue

        finish_trader_dialogue(game_state)
        state.trader_tab = "healing"
        return
    if npc["type"] == "blacksmith":
        from acts.act_three.quests.blacksmith import finish_blacksmith_dialogue

        if finish_blacksmith_dialogue(game_state):
            state.blacksmith_forge_open = True
            state.npc_dialog_line_index = 0
            return
    close_npc_dialog(game_state, current_time)


def advance_npc_dialog(game_state, current_time):
    from acts.act_three.revisit.runtime import advance

    if advance(game_state, current_time):
        return
    state = game_state.act_three
    if state.npc_menu_from_console is not None:
        if state.npc_dialog_floor_index != game_state.floor_index or game_state.player.health <= 0 or game_state.game_won:
            close_npc_dialog(game_state, current_time)
        elif state.rune_menu is not None:
            from acts.act_three.rune_master.runtime import advance_menu

            advance_menu(game_state, current_time)
        return
    if state.npc_dialog_position is None:
        return

    npc = get_npc_at(game_state.floor, state.npc_dialog_position)
    if (
        state.npc_dialog_floor_index != game_state.floor_index
        or npc is None
        or game_state.player.health <= 0
        or game_state.game_won
    ):
        state.npc_dialog_position = None
        state.npc_dialog_floor_index = -1
        state.npc_dialog_phase = "closed"
        state.npc_dialog_started_at = 0
        state.trader_tab = None
        state.blacksmith_forge_open = False
        state.rune_menu = None
        return

    if npc["type"] == "rune_master" and state.rune_menu is not None:
        from acts.act_three.rune_master.runtime import advance_menu

        advance_menu(game_state, current_time)
        return

    elapsed = max(0, current_time - state.npc_dialog_started_at)
    if elapsed < NPC_TRANSITION_MS:
        return

    if state.npc_dialog_phase == "opening":
        state.npc_dialog_phase = "talk"
        state.npc_dialog_started_at += NPC_TRANSITION_MS
    elif state.npc_dialog_phase == "closing":
        state.npc_dialog_position = None
        state.npc_dialog_floor_index = -1
        state.npc_dialog_phase = "closed"
        state.npc_dialog_started_at = 0


def get_npc_animation(game_state, npc, current_time):
    if npc["type"] in ("trader", "rune_master"):
        return "idle_down", current_time // NPC_LOOP_FRAME_MS % NPC_FRAME_COUNT

    state = game_state.act_three
    if (
        state.npc_dialog_floor_index != game_state.floor_index
        or state.npc_dialog_position != npc["position"]
    ):
        return (
            "work_down",
            current_time // NPC_LOOP_FRAME_MS % NPC_FRAME_COUNT,
        )

    elapsed = max(0, current_time - state.npc_dialog_started_at)
    if state.npc_dialog_phase in ("opening", "closing"):
        frame = min(
            NPC_FRAME_COUNT - 1,
            elapsed // NPC_TRANSITION_FRAME_MS,
        )
        if state.npc_dialog_phase == "closing":
            frame = NPC_FRAME_COUNT - 1 - frame
        return "talk_start_down", frame

    return (
        "talk_idle_down",
        elapsed // NPC_LOOP_FRAME_MS % NPC_FRAME_COUNT,
    )
