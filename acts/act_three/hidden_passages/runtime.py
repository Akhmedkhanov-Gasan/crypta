from acts.act_three.hidden_passages.catalog import INTRO, OPEN_MS, PASSAGE_EXPLANATION, PRISONER_ENTER_MS, RELEASE_MS, TRAVEL_MS, WALK_STEP_MS
from acts.act_three.hidden_passages.world import interactable, passage_at, register_location, remove_wall_tiles


def cinematic_active(game_state):
    journey = game_state.act_three.passage_journey
    return journey is not None and journey["phase"] not in ("follow", "waiting_for_player")


def focus_cell(game_state):
    journey = game_state.act_three.passage_journey
    if journey is None or journey["phase"] in ("follow", "travel", "arrival", "arriving", "waiting_for_player", "explanation", "opening", "beckon", "entering"):
        return None
    if journey["phase"] == "discover":
        return journey["wall"]
    return journey.get("position", journey["wall"])


def interact(game_state, target, now):
    if not interactable(game_state, target):
        return False
    from systems.grid_geometry import can_reach_adjacent_cell

    floor = game_state.floor
    origin = floor.player_column, floor.player_row
    if not can_reach_adjacent_cell(floor.map, origin, target, floor.barriers, target_must_be_walkable=False):
        return False
    guide = floor.act_three_hidden_passage
    if guide is not None and guide["location"] == "pre_oracle" and guide.get("guide") == target:
        from acts.act_three.dialogue.runtime import queue_dialogue

        if not game_state.act_three.dialogue_queue:
            if game_state.player.act_three.penitent_key_found:
                queue_dialogue(game_state, "prisoner", "So he did let go of it. Keep that seal close. The last door won't open without it.")
            else:
                queue_dialogue(game_state, "prisoner", "The Penitent Blade still has the seal. Go back to the first floor of the old crypt, where you first woke up.")
        return True
    encounter = floor.confessor_encounter
    if encounter is not None and target == encounter["home"] and not encounter.get("prisoner_released"):
        passage = floor.act_three_hidden_passage
        if passage is None:
            from acts.act_three.hidden_passages.world import prepare_passage

            data = {"connectors": floor.connectors, "map": floor.map}
            prepare_passage(data, "confessor")
            floor.act_three_hidden_passage = data["act_three_hidden_passage"]
            floor.act_three_hidden_passages = data["act_three_hidden_passages"]
            passage = floor.act_three_hidden_passage
        encounter["prisoner_released"] = True
        from acts.act_three.enemies.confessor.geometry import apply_map

        apply_map(floor)
        register_location(game_state)
        game_state.act_three.passage_journey = {
            "phase": "release", "elapsed": 0, "updated_at": now,
            "position": encounter["home"], "wall": passage["wall"],
        }
        return True
    passage = passage_at(floor, target)
    if passage is not None and origin == passage["approach"]:
        from acts.act_three.hidden_passages.travel import open_travel_map

        if not passage["opened"]:
            passage.update(revealed=True, opening_at=now)
            remove_wall_tiles(floor, passage)
            game_state.act_three.passage_journey = {
                "phase": "discover", "elapsed": 0, "updated_at": now, "wall": target, "position": origin,
            }
        else:
            open_travel_map(game_state, now, passage)
        return True
    return False


def _stage(journey, phase, now):
    journey.update(phase=phase, elapsed=0, updated_at=now)


def _queue(game_state, lines):
    from acts.act_three.dialogue.runtime import queue_dialogue

    for text in lines:
        queue_dialogue(game_state, "prisoner", text)


def advance(game_state, now):
    from acts.act_three.hidden_passages.guide import maintain_guide
    from acts.act_three.hidden_passages.service_passages import prepare_service_passages

    maintain_guide(game_state)
    prepare_service_passages(game_state)
    journey = game_state.act_three.passage_journey
    if journey is None or game_state.player.health <= 0:
        return
    journey["elapsed"] += max(0, min(50, now - journey["updated_at"]))
    journey["updated_at"] = now
    phase, elapsed = journey["phase"], journey["elapsed"]
    floor = game_state.floor
    passage = passage_at(floor, journey["wall"])
    if phase == "discover" and elapsed >= OPEN_MS:
        passage["opened"] = True
        register_location(game_state, passage)
        game_state.act_three.passage_journey = None
        from acts.act_three.hidden_passages.travel import open_travel_map

        open_travel_map(game_state, now, passage)
        return
    if phase == "release" and elapsed >= RELEASE_MS:
        _stage(journey, "intro", now)
        from acts.act_three.dialogue.runtime import queue_dialogue

        _queue(game_state, INTRO[:1])
        queue_dialogue(
            game_state, game_state.player.subclass or "assassin",
            "You were locked up too. Did you ever see who brought prisoners down here?",
        )
        _queue(game_state, (
            "I heard boots and voices through the stone. Never saw their faces.",
            *INTRO[1:],
        ))
    elif phase in ("intro", "reveal") and not game_state.act_three.dialogue_queue and not game_state.dialogue.active:
        from acts.act_three.enemies.confessor.geometry import route

        allowed = {(x, y) for y, row in enumerate(floor.map) for x, value in enumerate(row) if value == "."}
        path = route(allowed, journey["position"], {passage["approach"]}, floor.barriers)
        if not path:
            return
        journey["path"] = path
        _stage(journey, "walking", now)
    elif phase == "walking":
        path = journey["path"]
        index = min(len(path) - 1, elapsed // WALK_STEP_MS)
        journey["position"] = path[index]
        if elapsed >= max(1, len(path) - 1) * WALK_STEP_MS:
            from acts.act_three.hidden_passages.guide import occupy_guide

            journey["position"] = passage["approach"]
            passage["guide"] = passage["approach"]
            occupy_guide(floor)
            _stage(journey, "waiting_for_player", now)
    elif phase == "waiting_for_player":
        from systems.grid_geometry import can_reach_adjacent_cell

        origin = floor.player_column, floor.player_row
        if (not game_state.act_three.dialogue_queue and not game_state.dialogue.active
                and can_reach_adjacent_cell(floor.map, origin, journey["position"], floor.barriers, target_must_be_walkable=False)):
            passage["revealed"] = True
            floor.explored_cells.add(passage["wall"])
            _stage(journey, "explanation", now)
            _queue(game_state, PASSAGE_EXPLANATION)
    elif phase == "explanation" and not game_state.act_three.dialogue_queue and not game_state.dialogue.active:
        from acts.act_three.hidden_passages.guide import remove_guide

        remove_guide(floor)
        passage["opening_at"] = now
        remove_wall_tiles(floor, passage)
        _stage(journey, "opening", now)
    elif phase == "opening" and elapsed >= OPEN_MS:
        passage["opened"] = True
        _stage(journey, "entering", now)
    elif phase == "beckon" and not game_state.act_three.dialogue_queue and not game_state.dialogue.active:
        _stage(journey, "entering", now)
    elif phase == "entering" and elapsed >= PRISONER_ENTER_MS:
        from acts.act_three.hidden_passages.guide import remove_guide
        from acts.act_three.hidden_passages.travel import prepare_destination

        remove_guide(floor)
        prepare_destination(game_state)
        _stage(journey, "follow", now)
    elif phase == "travel" and elapsed >= TRAVEL_MS:
        from acts.act_three.hidden_passages.travel import finish_travel

        finish_travel(game_state, journey, now)
    elif phase == "arriving" and elapsed >= 400:
        game_state.act_three.passage_journey = None
    elif phase == "arrival" and elapsed >= 400 and not game_state.act_three.dialogue_queue and not game_state.dialogue.active:
        game_state.act_three.passage_journey = None
