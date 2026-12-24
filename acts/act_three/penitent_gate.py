from functools import lru_cache
import random

from acts.act_three.room_generation import _bounds, _bounds_overlap, _translated
from acts.act_three.spawn_regions import reserved_spawn_positions, room_entrances
from acts.act_three.tmx_loader import load_tmx_floor


ARENA_PATH = "assets/maps/act_3/rooms/bosses/the_penitent_blade.tmx"
SLIDE_MS = 760
LOWER_CLEARANCE = 2
WALL_LAYERS = ("WallsBack", "WallsFront", "DecorBack", "DecorFront")
OVERLAY_LAYER = "secret_walls"


@lru_cache(maxsize=1)
def revisit_floor_index():
    from levels import FLOOR_CONFIGS

    return next(index for index, config in enumerate(FLOOR_CONFIGS) if config["act"] == 1 and config["act_floor"] == 1)


def retire_misplaced_arena(game_state):
    floor = game_state.floor
    route = game_state.act_three.passage_routes.get("penitent")
    journey = game_state.act_three.passage_journey
    if (route is not None and route["floor_index"] != revisit_floor_index()
            and (journey is None or journey.get("destination") != "penitent")):
        game_state.act_three.passage_routes.pop("penitent")
    gate = floor.penitent_gate
    if gate is None or game_state.floor_index == revisit_floor_index():
        return
    from acts.act_three.items.special import PENITENT_KEY
    from logic import PENITENT_CORPSE_TILE

    if gate.get("opening_at") is not None:
        advance_opening(floor, gate["opening_at"] + SLIDE_MS)
    x, y = gate["position"]
    if gate["open"]:
        floor.barriers.discard(((x - 1, y), (x, y)))
    for enemy in floor.enemies:
        if enemy.type == "the_penitent_blade" and floor.map[enemy.row][enemy.column] == PENITENT_CORPSE_TILE:
            row = floor.map[enemy.row]
            floor.map[enemy.row] = row[:enemy.column] + "." + row[enemy.column + 1:]
    floor.enemies[:] = [enemy for enemy in floor.enemies if enemy.type != "the_penitent_blade"]
    floor.dropped_consumables[:] = [drop for drop in floor.dropped_consumables if drop.kind != PENITENT_KEY]
    floor.act_three_hidden_passages[:] = [passage for passage in floor.act_three_hidden_passages if passage["location"] != "penitent"]
    floor.penitent_gate = None


@lru_cache(maxsize=1)
def arena_template():
    room = load_tmx_floor(ARENA_PATH)
    doors = [item["position"] for item in room["connectors"] if item["name"] == "secret_door"]
    if len(doors) != 1 or doors[0][0] != room["width"] - 1:
        raise ValueError("The Penitent arena requires one door on its east edge")
    door = doors[0]
    if room["map"][door[1]][door[0] - 1:door[0] + 1] != "..":
        raise ValueError("The Penitent arena requires a walkable east entrance")
    if door[1] + 1 >= room["height"] or room["map"][door[1] + 1][door[0] - 1:door[0] + 1] != "##":
        raise ValueError("The Penitent arena requires a solid lower edge beneath its entrance")
    if OVERLAY_LAYER not in room["tile_layers"]:
        raise ValueError("The Penitent arena requires the secret_walls overlay layer")
    return {**room, "connectors": []}, door


def _arena_inside_edge(room, edge_column):
    return {
        **room,
        "width": edge_column,
        "map": [row[:edge_column] for row in room["map"]],
        "tile_layers": {
            name: [row[:edge_column] for row in layer]
            for name, layer in room["tile_layers"].items() if name != OVERLAY_LAYER
        },
        "torches": [cell for cell in room["torches"] if cell[0] < edge_column],
    }


def choose_placement(floor, placements, reachable):
    room, door = arena_template()
    interior = _arena_inside_edge(room, door[0])
    origin = tuple(min(offset[axis] for _, offset in placements) for axis in (0, 1))
    reserved = reserved_spawn_positions(floor) | room_entrances(floor)
    reserved.update(floor["trial_safe_cells"])
    reserved.update(floor["torches"])
    reserved.update(enemy["position"] for enemy in floor["enemies"])
    bounds = [_bounds(template, offset) for template, offset in placements]
    options = []
    for host, (left, top) in placements:
        if not host.get("enemy_spawn_mode") or any(
            host.get(key) is not None for key in ("trial_entrance", "lantern_encounter", "rune_trial")
        ):
            continue
        wall_layers = [layer for name, layer in host["tile_layers"].items()
                       if name.split("_", 1)[0] in ("WallsBack", "WallsFront")]
        for row in range(3, host["height"] - LOWER_CLEARANCE):
            if not any(layer[row][0] for layer in wall_layers):
                continue
            approach = left + 1, top + row
            rows = range(row - 1, row + LOWER_CLEARANCE + 1)
            if any(host["map"][y][:2] != "#." or not host["tile_layers"]["Ground"][y][1] for y in rows):
                continue
            normalization = -origin[0], -origin[1]
            seam = {_translated((left, top + y), normalization) for y in rows}
            approaches = {_translated((left + 1, top + y), normalization) for y in rows}
            if not approaches <= reachable or (seam | approaches) & reserved:
                continue
            x, y = _translated(approach, normalization)
            if any(((x, y + step), (x, y + step + 1)) in floor["barriers"] for step in range(LOWER_CLEARANCE)):
                continue
            offset = left - interior["width"], approach[1] - door[1]
            if any(_bounds_overlap(_bounds(interior, offset), other) for other in bounds):
                continue
            options.append(offset)
    return (interior, random.choice(options)) if options else None


def install(floor):
    region = next(region for region in floor["spawn_regions"]
                  if region["source_path"].replace("\\", "/").endswith(ARENA_PATH))
    room, (door_x, door_y) = arena_template()
    x, y = region["right"], region["top"] + door_y
    layers = room["tile_layers"]
    position = x, y
    approach = x + 1, y
    bounds = region["left"], region["top"], region["right"], region["bottom"]
    left, top, right, bottom = bounds
    for enemy in floor["enemies"]:
        if enemy["type"] == "the_penitent_blade" and left <= enemy["position"][0] < right and top <= enemy["position"][1] < bottom:
            enemy["movement_bounds"] = (left, top, right - 1, bottom - 1)
    torches = [cell for cell in floor["torches"]
               if left <= cell[0] < right and top <= cell[1] < bottom]
    floor["torches"] = [cell for cell in floor["torches"] if cell not in torches]
    floor["penitent_gate"] = {
        "position": position,
        "approach": approach,
        "lower_clearance": tuple((approach[0], approach[1] + step) for step in range(1, LOWER_CLEARANCE + 1)),
        "bounds": bounds,
        "torches": torches,
        "opening_at": None,
        "open": False,
        "phase": "waiting",
        "ground_tile": layers["Ground"][door_y][door_x],
        "overlay_tiles": [
            (region["left"] + column, region["top"] + row, gid)
            for row, tiles in enumerate(layers[OVERLAY_LAYER])
            for column, gid in enumerate(tiles)
            if gid
        ],
    }


def player_in_entrance_room(floor, gate):
    wall_x, _ = gate["position"]
    approach_x, approach_y = gate["approach"]
    x, y = floor.player_column, floor.player_row
    return (x, y) == (approach_x, approach_y) or any(
        region["left"] == wall_x and region["right"] > approach_x
        and region["top"] <= approach_y < region["bottom"]
        and wall_x < x < region["right"] and region["top"] <= y < region["bottom"]
        for region in floor.act_three_room_regions
    )


def advance_discovery(game_state):
    floor = game_state.floor
    gate = floor.penitent_gate
    if not gate or gate.get("draft_noticed"):
        return

    from acts.act_three.dialogue.runtime import queue_dialogue

    speaker = game_state.player.subclass or "assassin"
    if player_in_entrance_room(floor, gate):
        gate["draft_noticed"] = True
        queue_dialogue(game_state, speaker, "Wait. There's a draft in here. Where's it coming from?")
        return

    state = game_state.act_three
    if (gate.get("memory_line_shown") or gate.get("open") or gate.get("opening_at") is not None
            or not state.passage_tutorial_complete or state.passage_journey is not None
            or game_state.player.act_three.penitent_key_found or game_state.floor_transition_started_at >= 0
            or state.dialogue_queue or game_state.dialogue.active):
        return
    hero = floor.player_column, floor.player_row
    origin = tuple(gate.setdefault("discovery_origin", hero))
    if hero != origin:
        gate["memory_line_shown"] = True
        queue_dialogue(game_state, speaker, "Nothing here looks the way I remember it... What changed?")


def begin_opening(floor, target, now):
    gate = floor.penitent_gate
    if gate is None or gate["open"] or target != gate["position"]:
        return False
    if (floor.player_column, floor.player_row) == gate["approach"] and gate["opening_at"] is None:
        gate["opening_at"] = now
        if "ground_tile" in gate:
            x, y = target
            order = {prefix: index for index, prefix in enumerate(WALL_LAYERS)}
            names = sorted(
                (name for name in floor.tile_layers if name.split("_", 1)[0] in order),
                key=lambda name: (order[name.split("_", 1)[0]],
                                  -int(name.rsplit("_", 1)[-1]) if name.rsplit("_", 1)[-1].isdigit() else 0),
            )
            gate["panel_tiles"] = [floor.tile_layers[name][y][x] for name in names
                                   if floor.tile_layers[name][y][x]]
            for name in names:
                floor.tile_layers[name][y][x] = 0
            floor.tile_layers["Ground"][y][x] = gate["ground_tile"]
    return True


def advance_opening(floor, now):
    gate = floor.penitent_gate
    if gate is None or gate["opening_at"] is None:
        return
    if now < gate["opening_at"]:
        gate["opening_at"] = now
    if now - gate["opening_at"] < SLIDE_MS:
        return
    x, y = gate["position"]
    line = floor.map[y]
    floor.map[y] = line[:x] + "." + line[x + 1:]
    floor.barriers.discard(((x - 1, y), (x, y)))
    floor.barriers.discard(((x, y), gate["approach"]))
    if gate.get("overlay_tiles"):
        overlay = floor.tile_layers.setdefault(OVERLAY_LAYER, [[0] * len(row) for row in floor.map])
        for column, row, gid in gate["overlay_tiles"]:
            overlay[row][column] = gid
    floor.torches.extend(cell for cell in gate.get("torches", ()) if cell not in floor.torches)
    gate["open"] = True
    gate["opening_at"] = None
    gate["closed_panel_tiles"] = gate.pop("panel_tiles", ())
