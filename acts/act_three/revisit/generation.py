import random

from acts.act_three.tmx_loader import load_tmx_floor
from acts.act_three.room_generation import _passage_positions, attach_act_three_passages
from acts.act_three.bloody_altar.generation import place_random_altar
from acts.act_three.npc_generation import find_fixture_position, occupy_fixture
from acts.act_three.spawn_regions import reserved_spawn_positions, room_entrances
from acts.act_three.world_geometry import reachable_cells
from acts.act_three.enemies.generation import populate_act_three_enemies
from acts.act_three.crate_generation import populate_act_three_crates
from acts.act_three.chest_generation import populate_act_three_chests
from acts.act_three.mining.generation import populate_ores
from acts.act_three.mining.settings import REVISIT_ORE_SPAWN_SETTINGS
from acts.act_three.revisit.layout import generate_revisit_layout, layout_config


def revisit_indices():
    from levels import FLOOR_CONFIGS

    return [i for i, config in enumerate(FLOOR_CONFIGS)
            if (config["act"] == 2 and config["act_floor"] <= 3)
            or config["act"] == 1]


def passage_targets(index):
    from levels import FLOOR_CONFIGS

    indices = sorted(revisit_indices())
    refuge = next(i for i, config in enumerate(FLOOR_CONFIGS) if config.get("hidden_passage_room"))
    position = indices.index(index)
    upper = indices[position + 1] if position + 1 < len(indices) else refuge
    lower = indices[position - 1] if position else None
    upper_arrival = "exit_down" if upper == refuge else "exit_up"
    return {"exit_up": (lower, "exit_down" if lower is not None else None),
            "exit_down": (upper, upper_arrival)}


def place_pedestal(floor):
    reachable = reachable_cells(floor["map"], floor["player_start"], floor["barriers"])
    excluded = reserved_spawn_positions(floor) | set(floor["torches"])
    for x, y in room_entrances(floor):
        excluded.update((x + dx, y + dy) for dx in range(-1, 2) for dy in range(-1, 2))
    walls = set()
    for name, layer in floor["tile_layers"].items():
        if name == "WallsBack" or name.startswith("WallsBack_"):
            walls.update((x, y) for y, row in enumerate(layer) for x, gid in enumerate(row) if gid)
        elif name.split("_", 1)[0] in ("DecorBack", "DecorFront", "Torches"):
            excluded.update((x, y) for y, row in enumerate(layer) for x, gid in enumerate(row) if gid)
    candidates = [(x, y) for x, y in sorted(walls)
                  if 0 <= y < len(floor["map"]) - 1
                  and 0 <= x < len(floor["map"][y]) and floor["map"][y][x] == "#"
                  and (x, y + 1) in reachable and (x, y) not in excluded
                  and (x, y + 1) not in excluded
                  and ((x, y), (x, y + 1)) not in floor["barriers"]]
    random.shuffle(candidates)
    selected = []
    for cell in candidates:
        if all(abs(cell[0] - other[0]) + abs(cell[1] - other[1]) >= 3 for other in selected):
            selected.append(cell)
        if len(selected) == 3:
            break
    if len(selected) != 3:
        raise ValueError("Revisit floor needs three accessible north-wall rune sites")
    floor["trial_safe_cells"] = set(floor.get("trial_safe_cells", ())) | {(x, y + 1) for x, y in selected}
    regions = [region for region in floor["spawn_regions"] if region["enabled"]]
    position, _ = find_fixture_position(floor, (1, 1), regions=regions)
    floor["act_three_revisit"]["pedestal"] = {
        "position": position, "runes": tuple(selected), "activated": set(),
        "activation_times": {}, "claimed": False, "awakened_at": -1,
    }
    occupy_fixture(floor, position, (1, 1))


def build_floor(index):
    from levels import FLOOR_CONFIGS
    from game.floor_identity import tower_floor_number
    from acts.act_three.enemies.difficulty import revisit_depth

    original = FLOOR_CONFIGS[index]
    if original.get("boss_room_layout") == "warden_arena":
        floor = load_tmx_floor("assets/maps/act_3/rooms/act_2_rooms/warden_room.tmx")
        gate = next(item for item in floor["connectors"] if item["name"] == "exit_up")
        floor["player_start"] = _passage_positions(gate)[1]
        floor["enemies"] = []
        floor["act_three_revisit"] = {"boss_corpse": floor.get("boss_corpse"), "corpse_spoken": False}
    else:
        config = layout_config(original["act"], original["act_floor"])
        if original["act"] == 1 and original["act_floor"] == 1:
            config["required_room_paths"] = ("assets/maps/act_3/rooms/act_2_rooms/dead_merchants.tmx",)
        elif original.get("treasury_room"):
            config["required_room_paths"] = ("assets/maps/act_3/rooms/act_2_rooms/treasury.tmx",)
        for attempt in range(8):
            floor = generate_revisit_layout(config)
            floor["act_three_revisit"] = {
                "original_act": original["act"], "original_act_floor": original["act_floor"],
                "merchant_bodies": floor.get("merchant_bodies", []),
                "loop_version": floor.get("revisit_loop_version", 0),
            }
            if floor.get("revisit_treasury") is not None:
                from acts.act_three.revisit.treasury import prepare_trial

                prepare_trial(floor)
            try:
                if original.get("rune_room"):
                    place_pedestal(floor)
                if original.get("bloody_altar"):
                    place_random_altar(floor)
                    floor["act_three_bloody_altar"]["legacy"] = True
                    floor["bloody_altar"] = {"position": floor["act_three_bloody_altar"]["position"]}
                break
            except ValueError:
                if attempt == 7:
                    raise
        populate_act_three_enemies(floor, 2)
        populate_act_three_chests(floor, 2)
        populate_act_three_crates(floor)
    floor["presentation_act"] = 3
    floor["population_stage"] = revisit_depth(index)
    floor["combat_depth"] = floor["population_stage"]
    floor["passage_targets"] = passage_targets(index)
    attach_act_three_passages(floor, index, len(FLOOR_CONFIGS))
    floor["passages"] = [passage for passage in floor["passages"] if passage["target_floor_index"] is not None]
    populate_ores(
        floor,
        REVISIT_ORE_SPAWN_SETTINGS.get(tower_floor_number(index)),
        allow_room_interior=True,
    )
    reachable = reachable_cells(floor["map"], floor["player_start"], floor["barriers"])
    if any(passage["trigger_position"] not in reachable for passage in floor["passages"]):
        raise ValueError("Revisit floor has an unreachable staircase approach")
    return floor
