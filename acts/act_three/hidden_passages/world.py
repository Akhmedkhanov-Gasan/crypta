def prepare_passage(data, location):
    markers = [item for item in data["connectors"] if item["name"] == "secret_passage" or item["name"].startswith("secret_passage_")]
    if not markers:
        raise ValueError(f"Missing secret_passage marker: {data.get('source_path', location)}")
    passages = []
    for index, marker in enumerate(markers):
        wall = tuple(marker["position"])
        passages.append({
            "location": location if index == 0 else f"{location}:{wall[0]}:{wall[1]}",
            "wall": wall, "approach": (wall[0], wall[1] + 1),
            "revealed": False, "opened": False, "opening_at": -1,
        })
        x, y = wall
        line = data["map"][y]
        data["map"][y] = line[:x] + "#" + line[x + 1:]
    data["act_three_hidden_passage"] = passages[0]
    data["act_three_hidden_passages"] = passages


def prepare_refuge(data):
    prepare_passage(data, "pre_oracle")
    passage = data["act_three_hidden_passage"]
    data["player_start"] = passage["approach"]
    data["presentation_act"] = 3
    data["passages"] = []
    data["stairs"] = (-100, -100)
    data["enemies"] = []
    from levels import FLOOR_CONFIGS
    from acts.act_three.room_generation import attach_act_three_passages

    for item in data["connectors"]:
        if item["name"] == "exit_south":
            item["name"] = "exit_down"
    index = next(i for i, config in enumerate(FLOOR_CONFIGS) if config.get("hidden_passage_room"))
    target = next(i for i, config in enumerate(FLOOR_CONFIGS) if config["act"] == 2 and config["act_floor"] == 3)
    data["passage_targets"] = {"exit_down": (target, "exit_down")}
    attach_act_three_passages(data, index, len(FLOOR_CONFIGS))
    return data


def all_passages(floor):
    passages = list(floor.act_three_hidden_passages)
    primary = floor.act_three_hidden_passage
    if primary is not None and not any(item["wall"] == primary["wall"] for item in passages):
        passages.insert(0, primary)
    return [item for item in passages if not item.get("retired")]


def passage_at(floor, position):
    return next((item for item in all_passages(floor) if item["wall"] == position), None)


def remove_wall_tiles(floor, passage=None):
    passage = floor.act_three_hidden_passage if passage is None else passage
    x, y = passage["wall"]
    for name, layer in floor.tile_layers.items():
        if name.split("_", 1)[0] in ("WallsBack", "WallsFront", "DecorBack", "DecorFront", "GroundDetails"):
            if 0 <= y < len(layer) and 0 <= x < len(layer[y]):
                layer[y][x] = 0


def register_location(game_state, passage=None):
    floor = game_state.floor
    passage = floor.act_three_hidden_passage if passage is None else passage
    if passage is None:
        return
    game_state.act_three.passage_routes[passage["location"]] = {
        **game_state.act_three.passage_routes.get(passage["location"], {}),
        "floor_index": game_state.floor_index,
        "wall": passage["wall"], "approach": passage["approach"],
        **{name: passage[name] for name in ("act", "floor_number", "floor_name", "name", "description", "available", "services") if name in passage},
    }


def interactable(game_state, target):
    floor = game_state.floor
    encounter = floor.confessor_encounter
    prisoner = encounter is not None and encounter["phase"] == "complete" and not encounter.get("prisoner_released")
    passage = passage_at(floor, target)
    journey = game_state.act_three.passage_journey
    learned = game_state.act_three.passage_tutorial_complete or (journey is not None and journey["phase"] == "follow")
    guide = floor.act_three_hidden_passage
    if (journey is None and learned and guide is not None and guide["location"] == "pre_oracle"
            and guide.get("guide") == target):
        return True
    if journey is not None and not learned:
        passage = None
    return bool((prisoner and target == encounter["home"]) or (passage and (passage["revealed"] or learned)))
