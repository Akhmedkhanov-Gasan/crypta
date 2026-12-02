from copy import deepcopy

from acts.act_three.room_generation import _compose, _shift_edge, _translated
from acts.act_three.tmx_loader import load_tmx_floor


ROOM_PATH = "assets/maps/act_3/rooms/secrets/secret_room_01.tmx"


def load_secret_room():
    room = load_tmx_floor(ROOM_PATH)
    doors = [item for item in room["connectors"] if item["name"] == "secret_door"]
    if len(doors) != 1 or doors[0]["position"][1] != room["height"] - 1:
        raise ValueError("The secret room requires one secret_door on its bottom row")
    return room, doors[0]["position"]


def attach_secret_rooms(floor):
    markers = floor.get("secret_room_markers", [])
    if not markers:
        return floor
    if len(markers) != 1:
        raise ValueError("A floor requires at most one secret_room marker")
    target = markers[0]
    room, door = load_secret_room()
    left = target[0] - door[0]
    if not (0 <= left and left + room["width"] <= floor["width"] and target[1] in (0, 1)):
        raise ValueError("The secret room marker must be on a north wall with room for its full width")
    wall_layers = [
        layer for name, layer in floor["tile_layers"].items()
        if name == "WallsBack" or name.startswith("WallsBack_")
    ]
    if not any(layer[target[1]][target[0]] for layer in wall_layers):
        raise ValueError("The secret room marker requires a WallsBack tile")
    return compose_secret_room(floor, [(floor, (0, 0))], [], 0, target, room, door)


def compose_secret_room(floor, placements, connections, host_index, target, room, door):
    host, host_offset = placements[host_index]
    local_column, local_row = target
    target = _translated(target, host_offset)
    offset = target[0] - door[0], target[1] - door[1]
    room = deepcopy(room)
    room["tile_layers"] = {
        (name if name == "Torches" or name.startswith("Torches_")
         or name.startswith("secret_walls_front_") else f"secret_room_{name}"): layer
        for name, layer in room["tile_layers"].items()
    }
    room["connectors"] = []
    combined = _compose([*placements, (room, offset)], connections)
    original_min = tuple(min(position[axis] for _, position in placements) for axis in (0, 1))
    normalization = tuple(-min(original_min[axis], offset[axis]) for axis in (0, 1))
    shift = _translated(original_min, normalization)
    wall = _translated(target, normalization)
    left, top = _translated(offset, normalization)
    right = left + room["width"]
    host_origin = _translated(host_offset, normalization)
    for template, position in placements:
        x, y = _translated(position, normalization)
        for local_row, line in enumerate(template["map"]):
            existing = combined["map"][y + local_row]
            combined["map"][y + local_row] = existing[:x] + line + existing[x + len(line):]
    row = list(combined["map"][wall[1]])
    row[wall[0]] = "S"
    combined["map"][wall[1]] = "".join(row)
    for name, layer in combined["tile_layers"].items():
        if name == "WallsBack" or name.startswith("WallsBack_"):
            layer[wall[1]][wall[0]] = 0
    ground = combined["tile_layers"]["Ground"]
    if not ground[wall[1]][wall[0]]:
        ground[wall[1]][wall[0]] = room["tile_layers"]["secret_room_Ground"][door[1] - 1][door[0]]
    passage_cells = [(wall[0], y) for y in range(host_origin[1], wall[1])]
    passage = {wall, *passage_cells}
    combined["barriers"].update(_shift_edge(edge, shift) for edge in floor["barriers"])
    combined["barriers"] = {edge for edge in combined["barriers"] if not passage.intersection(edge)}
    room_torches = [
        _translated(position, (left, top))
        for position in room["torches"]
    ]
    combined["torches"] = [
        position for position in combined["torches"] if position not in room_torches
    ]
    return {
        **floor,
        **combined,
        "width": len(combined["map"][0]),
        "height": len(combined["map"]),
        "stairs": _translated(floor["stairs"], shift),
        "visual_seed": floor["visual_seed"],
        "tmx_origin": _translated(floor.get("tmx_origin", (0, 0)), shift),
        "secret_room_markers": [],
        "secret_walls": [{
            "position": wall,
            "started_at": -1,
            "bounds": (left, top, right, host_origin[1]),
            "torches": room_torches,
            "passage_cells": passage_cells,
            "decor": [
                (name, layer[local_row][local_column])
                for name, layer in host["tile_layers"].items()
                if (name == "DecorBack" or name.startswith("DecorBack_"))
                and layer[local_row][local_column]
            ],
        }],
    }
