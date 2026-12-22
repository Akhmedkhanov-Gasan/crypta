from functools import lru_cache
import random

from acts.act_three.room_generation import _bounds, _bounds_overlap, _translated
from acts.act_three.spawn_regions import reserved_spawn_positions, room_entrances
from acts.act_three.tmx_loader import load_tmx_floor


ARENA_PATH = "assets/maps/act_3/rooms/bosses/the_penitent_blade.tmx"
SLIDE_MS = 760
WALL_LAYERS = ("WallsBack", "WallsFront", "DecorBack", "DecorFront")
OVERLAY_LAYER = "secret_walls"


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
        for row in range(3, host["height"] - 1):
            if not any(layer[row][0] for layer in wall_layers):
                continue
            approach = left + 1, top + row
            rows = range(row - 1, row + 2)
            if any(host["map"][y][:2] != "#." or not host["tile_layers"]["Ground"][y][1] for y in rows):
                continue
            normalization = -origin[0], -origin[1]
            seam = {_translated((left, top + y), normalization) for y in rows}
            approaches = {_translated((left + 1, top + y), normalization) for y in rows}
            if not approaches <= reachable or (seam | approaches) & reserved:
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
