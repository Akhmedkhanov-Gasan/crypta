from game.dialogue import DialogueState, hold_dialogue


PLAYER_DEATH_TIME_SCALE = 3
WORLD_COLOR_FADE_MS = 3600
APPEAR_MS = 5200
APPEAR_FADE_MS = 2400
KNEEL_MS = 7900
DIALOGUE_MS = 9800
FAREWELL_MS = 15200
END_MS = 18000
LINES = {
    "berserker": "There. The anger has gone quiet. I wish it had left you something else. Rest now; the stones will keep the warmth a little longer.",
    "paladin": "You kept your oath. It did not keep you. I am sorry, for what that is worth. The light will find another pair of hands.",
    "assassin": "No footsteps this time. No need to watch the door. I would say they cannot find you here, but I doubt they are still looking.",
    "archer": "Your hand is still reaching for the string. Leave it. Whatever you saw beyond these walls will have to go on without you.",
    "warlock": "So this is what they left you when the bargain ended. I had hoped for more. They seldom trouble themselves with what remains.",
    "summoner": "You may stop calling. Whether they cannot hear you, or have chosen not to answer, I could not say. It is quiet all the same.",
}
FALLBACK_LINE = "I remember helping you rise. There is less to be done this time. Rest, if you can. The tower will carry on."


def begin_death_scene(game_state, current_time):
    state = game_state.act_three
    if state.death_scene is not None:
        return state.death_scene
    floor = game_state.floor
    origin = (floor.player_column, floor.player_row)
    candidates = [(origin[0] + dx, origin[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    position = next((
        (x, y) for x, y in candidates
        if 0 <= y < len(floor.map) and 0 <= x < len(floor.map[y])
        and floor.map[y][x] == "."
        and not any(
            enemy.column <= x < enemy.column + enemy.footprint_width
            and enemy.row <= y < enemy.row + enemy.footprint_height
            for enemy in floor.enemies
        )
    ), None)
    state.death_scene = {
        "frozen_at": current_time,
        "updated_at": current_time,
        "elapsed": 0,
        "background": None,
        "camera": (0, 0),
        "player_position": (0, 0),
        "old_man_position": position,
    }
    state.map_open = False
    state.altar_menu_open = False
    state.rune_menu = None
    state.blacksmith_forge_open = False
    state.npc_dialog_phase = "closed"
    state.trader_tab = None
    state.sidebar_tab = "closed"
    state.dialogue_queue.clear()
    game_state.dialogue = DialogueState()
    return state.death_scene


def advance_death_scene(game_state, current_time):
    from acts.act_three.presentation.combat_effects import record_player_death_feedback

    record_player_death_feedback(game_state, current_time)
    scene = begin_death_scene(game_state, game_state.player.death_animation_started_at)
    elapsed = scene["elapsed"] + max(0, current_time - scene["updated_at"])
    scene["updated_at"] = current_time
    line = LINES.get(game_state.player.subclass, FALLBACK_LINE)
    held = hold_dialogue(game_state, "act_three_death", elapsed, ((DIALOGUE_MS, FAREWELL_MS, line),))
    scene["elapsed"] = held


def handle_death_event(event, game_state, current_time, position, size):
    import pygame

    from application.dialogue_input import handle_dialogue_event
    from acts.act_three.presentation.death_scene import menu_button_rect

    if (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE)
            and not getattr(event, "repeat", False)):
        return "menu"
    scene = game_state.act_three.death_scene
    if scene is None or handle_dialogue_event(game_state, event, current_time):
        return None
    if scene["elapsed"] >= END_MS:
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and position is not None and menu_button_rect(size).collidepoint(position):
            return "menu"
    elif (event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and not getattr(event, "repeat", False)
          or event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
        if scene["elapsed"] < DIALOGUE_MS:
            scene["elapsed"] = DIALOGUE_MS
        else:
            scene["elapsed"] = END_MS
        scene["updated_at"] = current_time
    return None
