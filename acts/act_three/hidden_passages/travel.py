from acts.act_three.hidden_passages.catalog import ARRIVAL
from acts.act_three.hidden_passages.world import all_passages, passage_at, register_location, remove_wall_tiles


def prepare_destination(game_state):
    from game.factories import create_floor_state
    from levels import FLOOR_CONFIGS

    index = next(i for i, config in enumerate(FLOOR_CONFIGS) if config.get("hidden_passage_room"))
    floor = game_state.visited_floors.get(index)
    if floor is None:
        floor = create_floor_state(index, trial_subclass=game_state.player.subclass)
        game_state.visited_floors[index] = floor
    from acts.act_three.revisit.travel import ensure_refuge_exit

    ensure_refuge_exit(floor)
    passage = floor.act_three_hidden_passage
    passage.update(revealed=True, opened=True)
    remove_wall_tiles(floor)
    game_state.act_three.passage_routes["pre_oracle"] = {
        "floor_index": index, "wall": passage["wall"], "approach": passage["approach"],
    }


def open_travel_map(game_state, now, passage=None):
    from acts.act_three.input.character_panel import set_sidebar_tab

    state = game_state.act_three
    if passage is None:
        origin = game_state.floor.player_column, game_state.floor.player_row
        passage = next((item for item in all_passages(game_state.floor) if item["approach"] == origin), game_state.floor.act_three_hidden_passage)
    register_location(game_state, passage)
    set_sidebar_tab(game_state, "closed")
    location = passage["location"]
    state.map_mode = "passages"
    state.passage_hover = None
    state.passage_pressed = None
    state.passage_origin = (game_state.floor_index, passage["wall"])
    state.passage_selection = next((key for key, route in state.passage_routes.items()
                                    if key != location and route.get("available", True)), location)
    tutorial_destination = (
        location == "confessor" and not state.passage_tutorial_complete
        and not state.passage_tutorial_map_opened
        and "pre_oracle" in state.passage_routes
        and state.passage_routes["pre_oracle"].get("available", True)
    )
    if tutorial_destination:
        state.passage_selection = "pre_oracle"
    from acts.act_three.hidden_passages.map_navigation import initialize

    initialize(game_state, now, reveal_selected=tutorial_destination)
    if tutorial_destination:
        from acts.act_three.hidden_passages.map_motion import reveal_focus

        reveal_focus(game_state)
        state.passage_tutorial_map_opened = True
    state.map_open = True
    state.map_opened_at = now
    state.map_closing_at = -1
    state.map_drag_anchor = None


def start_travel(game_state, destination, now):
    state = game_state.act_three
    floor = game_state.floor
    passage = passage_at(floor, state.passage_origin[1]) if state.passage_origin is not None else None
    route = state.passage_routes.get(destination)
    if (passage is None or route is None or not route.get("available", True) or destination == passage["location"] or not passage["opened"]
            or state.passage_origin != (game_state.floor_index, passage["wall"])
            or (floor.player_column, floor.player_row) != passage["approach"]):
        return False
    state.map_open = False
    state.map_closing_at = -1
    state.map_mode = "floor"
    state.passage_hover = None
    state.passage_pressed = None
    state.passage_journey = {
        "phase": "travel", "elapsed": 0, "updated_at": now,
        "destination": destination, "wall": passage["wall"],
    }
    game_state.player.act_three.facing_direction = (0, -1)
    game_state.player.movement_origin = None
    return True


def finish_travel(game_state, journey, now):
    from acts.act_three.dialogue.runtime import queue_dialogue

    state = game_state.act_three
    route = state.passage_routes[journey["destination"]]
    floor = game_state.floor if route["floor_index"] == game_state.floor_index else game_state.visited_floors[route["floor_index"]]
    game_state.visited_floors[game_state.floor_index] = game_state.floor
    game_state.floor_index = route["floor_index"]
    game_state.floor = floor
    floor.player_column, floor.player_row = route["approach"]
    floor.visible_cells.clear()
    player = game_state.player
    player.movement_origin = None
    player.movement_animation_started_at = 0
    player.teleport_camera_origin = None
    player.teleport_transition_started_at = 0
    player.act_three.facing_direction = (0, 1)
    game_state.player_attack_targets = []
    game_state.clear_events()
    state.passage_origin = None
    if journey["destination"] == "pre_oracle" and not state.passage_tutorial_complete:
        state.passage_tutorial_complete = True
        wall = route["wall"]
        approach = route["approach"]
        available = [(approach[0] - 1, approach[1]), (approach[0] + 1, approach[1]), (approach[0], approach[1] + 1)]
        position = next((cell for cell in available if 0 <= cell[1] < len(floor.map)
                         and 0 <= cell[0] < len(floor.map[cell[1]]) and floor.map[cell[1]][cell[0]] == "."), None)
        if position is not None and not state.passage_prisoner_departed:
            from acts.act_three.hidden_passages.guide import occupy_guide

            floor.act_three_hidden_passage["guide"] = position
            occupy_guide(floor)
        for speaker, text in ARRIVAL:
            queue_dialogue(
                game_state,
                (player.subclass or "assassin") if speaker == "player" else speaker,
                text,
            )
        state.passage_journey = {"phase": "arrival", "elapsed": 0, "updated_at": now, "wall": wall}
    else:
        if journey["destination"] == "pre_oracle":
            from acts.act_three.hidden_passages.guide import restore_refuge_guide

            restore_refuge_guide(game_state, floor, route["approach"])
        state.passage_journey = {"phase": "arriving", "elapsed": 0, "updated_at": now, "wall": route["wall"]}
