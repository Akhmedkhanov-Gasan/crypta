from acts.act_three.presentation.blacksmith import _blacksmith_is_open, draw_blacksmith
from acts.act_three.presentation.trader import draw_trader
from acts.act_three.presentation.npcs import draw_npc_dialog
from presentation.window_transitions import window_transitions


def draw_npc_windows(screen, game_state, fonts, assets, current_time, mouse_position):
    transitions = window_transitions(assets, "npc_window_transitions", screen, game_state)
    state = game_state.act_three
    forge_open = _blacksmith_is_open(game_state)
    dialogue_open = (
        state.npc_dialog_position is not None
        and state.npc_dialog_phase in ("opening", "talk")
        and state.trader_tab is None
        and not forge_open
    )
    dialogue = transitions.draw(
        "dialogue", screen, dialogue_open, current_time,
        lambda layer: draw_npc_dialog(layer, game_state, fonts),
        offset=(0, 0),
    )
    trade = transitions.draw(
        "trader", screen, game_state.act_three.trader_tab is not None, current_time,
        lambda layer: draw_trader(layer, game_state, assets, current_time, mouse_position),
        offset=(0, 0),
    )
    forge = transitions.draw(
        "blacksmith", screen, forge_open, current_time,
        lambda layer: draw_blacksmith(layer, game_state, fonts, assets, current_time),
        offset=(0, 0),
    )
    return trade or forge or dialogue
