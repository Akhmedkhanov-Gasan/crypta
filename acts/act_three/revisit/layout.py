import random
from pathlib import Path

from acts.act_three.layout_generation import _seal_boundaries, _valid_floor, _validate_template
from acts.act_three.penitent_gate import choose_placement, install
from acts.act_three.room_connections import extend_layout, placement_options
from acts.act_three.room_generation import _compose, _passage_positions, _structural_connectors, _translated
from acts.act_three.tmx_loader import load_tmx_floor
from acts.act_three.world_geometry import reachable_cells


ROOM_ROOT = "assets/maps/act_3/rooms"
ENTRY = "room_entry/room_entry_03.tmx"
TURN_NE = "corridor_l_junction/corridor_l_junction_ne_01.tmx"
TURN_NW = "corridor_l_junction/corridor_l_junction_nw_01.tmx"
EXIT_NORTH = "room_exit/room_exit_01.tmx"
EXIT_WEST = "room_exit/room_exit_02.tmx"


def layout_config(act, act_floor):
    return {"original_act": act, "original_act_floor": act_floor}


def _recipes(config):
    required = tuple(Path(path).name for path in config.get("required_room_paths", ()))
    if required == ("dead_merchants.tmx",):
        return [(
            (TURN_NW, "south"),
            ("regular/room_regular_we_02.tmx", "west"),
            (TURN_NE, "west"),
            ("corridor_straight_ns_01.tmx", "north", 3),
            ("corridor_l_junction/corridor_l_junction_se_01.tmx", "north", 4),
            ("regular/room_regular_we_06.tmx", "east"),
            ("room_t_junction/room_t_junction_swe_04.tmx", "east"),
            (EXIT_WEST, "east"),
        )]
    if required == ("treasury.tmx",):
        return [(
            ("room_t_junction/room_t_junction_sne_03.tmx", "south"),
            ("act_2_rooms/treasury.tmx", "east"),
            (TURN_NE, "south"),
            (EXIT_WEST, "east"),
        )]
    if required:
        raise ValueError(f"No compact revisit recipe for required rooms: {required}")
    recipes = [
        ((TURN_NE, "south"), (f"regular/{name}", "east"), (TURN_NW, "east"), (EXIT_NORTH, "north"))
        for name in ("room_regular_we_03.tmx", "room_regular_we_06.tmx")
    ]
    north_south = ["room_regular_ns_01.tmx", "room_regular_ns_04.tmx"]
    if config["original_act"] == 2:
        north_south.append("room_regular_ns_05.tmx")
    recipes.extend(
        ((f"regular/{name}", "south"), (TURN_NE, "south"), (EXIT_WEST, "east"))
        for name in north_south
    )
    return recipes


def generate_revisit_layout(config):
    project_root = Path(__file__).resolve().parents[3]
    templates = {}

    def template(path):
        if path not in templates:
            room = load_tmx_floor(project_root / ROOM_ROOT / path)
            if path == ENTRY and room["player_start"] is None:
                gate = next(connector for connector in room["connectors"] if connector["name"] == "exit_up")
                room["player_start"] = _passage_positions(gate)[1]
            _validate_template(room)
            templates[path] = room
        return templates[path]

    recipes = _recipes(config)
    random.shuffle(recipes)
    first_floor = config["original_act"] == 1 and config["original_act_floor"] == 1
    entry = template("act_2_rooms/dead_merchants.tmx" if first_floor else ENTRY)
    if first_floor:
        gate = next(connector for connector in entry["connectors"] if connector["name"] == "exit_north")
        entry["player_start"] = _passage_positions(gate)[1]
    maximum_size = (39, 31) if first_floor else (35, 31) if config["original_act"] == 1 else (39, 35)
    for recipe in recipes:
        placements = [(entry, (0, 0))]
        frontier = _structural_connectors(entry)
        connections = []
        for path, direction, *anchor in recipe:
            opening_index = next((index for index, opening in enumerate(frontier)
                                  if opening["direction"] == direction
                                  and (not anchor or opening.get("room_origin", (0, 0)) == placements[anchor[0]][1])), None)
            if opening_index is None:
                break
            options = placement_options(placements, frontier, [template(path)], opening_index,
                                        maximum_size=maximum_size)
            if not options:
                break
            placements, frontier, connections = extend_layout(placements, frontier, connections, options[0])
        else:
            if frontier:
                continue
            floor = _compose(placements, connections)
            _seal_boundaries(floor, placements, connections)
            reachable = reachable_cells(floor["map"], floor["player_start"], floor["barriers"])
            if not _valid_floor(floor, reachable):
                continue
            if first_floor:
                arena = choose_placement(floor, placements, reachable)
                if arena is None:
                    continue
                previous_start = floor["player_start"]
                previous_stairs = floor["stairs"]
                placements.append(arena)
                floor = _compose(placements, connections)
                shift = tuple(new - old for new, old in zip(floor["player_start"], previous_start))
                floor["stairs"] = _translated(previous_stairs, shift)
                _seal_boundaries(floor, placements, connections)
                install(floor)
                floor["revisit_loop_version"] = 2
            return floor
    raise ValueError("Compact revisit recipes no longer fit their room connectors; check the edited TMX rooms")
