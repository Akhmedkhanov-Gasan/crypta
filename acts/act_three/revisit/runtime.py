from acts.act_three.revisit.pedestal import advance as advance_pedestal
from acts.act_three.revisit.treasury import advance as advance_treasury
from acts.act_three.dialogue.runtime import queue_dialogue


def advance(game_state, now):
    from acts.act_three.revisit.travel import refresh_passages

    refresh_passages(game_state.floor, game_state.floor_index)
    advance_treasury(game_state, now)
    data = game_state.floor.act_three_revisit
    if data is not None and not data.get("merchants_spoken") and game_state.player.health > 0:
        origin = game_state.floor.player_column, game_state.floor.player_row
        if any(position in game_state.floor.visible_cells and abs(position[0] - origin[0]) + abs(position[1] - origin[1]) <= 2
               for position in data.get("merchant_bodies", ())):
            data["merchants_spoken"] = True
            queue_dialogue(game_state, game_state.player.subclass or "hero", "Hm... nothing but bones now.")
    return advance_pedestal(game_state, now)
