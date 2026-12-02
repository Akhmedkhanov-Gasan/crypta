import random
from pathlib import Path

from acts.act_three.enemies.generation import enemy_spawn_cells
from acts.act_three.room_generation import _bounds, _bounds_overlap, _translated
from acts.act_three.secrets.generation import compose_secret_room, load_secret_room
from acts.act_three.spawn_regions import reserved_spawn_positions, room_entrances
from acts.act_three.world_geometry import reachable_cells


def attach_random_secret_room(floor, placements, connections):
    room, door = load_secret_room()
    original_min = tuple(min(offset[axis] for _, offset in placements) for axis in (0, 1))
    normalization = -original_min[0], -original_min[1]
    occupied = reserved_spawn_positions(floor) | set(floor.get("trial_safe_cells", ()))
    occupied.update(floor.get("torches", ()))
    for enemy in floor["enemies"]:
        occupied.update(enemy_spawn_cells(enemy["type"], enemy["position"]))
    reachable = reachable_cells(floor["map"], floor["player_start"], floor["barriers"], blocked=occupied - {floor["player_start"]})
    entrances = room_entrances(floor)
    bounds = [_bounds(template, offset) for template, offset in placements]
    options = []
    for host_index, (host, host_offset) in enumerate(placements):
        if not host.get("enemy_spawn_mode") or Path(host["source_path"]).name.startswith("corridor_"):
            continue
        if host.get("trial_entrance") is not None or host.get("lantern_encounter") is not None or host.get("rune_trial") is not None:
            continue
        wall_layers = [layer for name, layer in host["tile_layers"].items()
                       if name == "WallsBack" or name.startswith("WallsBack_")]
        if host["height"] < 3:
            continue
        for column in range(door[0], host["width"] - (room["width"] - door[0]) + 1):
            target = column, 1
            if not any(layer[1][column] for layer in wall_layers):
                continue
            position = _translated(target, _translated(host_offset, normalization))
            approach = position[0], position[1] + 1
            if approach not in reachable or {position, (position[0], position[1] - 1), approach}.intersection(occupied):
                continue
            if any(abs(position[0] - x) <= 1 and abs(position[1] - y) <= 1 for x, y in entrances):
                continue
            left = column - door[0]
            if any(host["map"][y][x] != "#" for y in (0, 1) for x in range(left, left + room["width"])):
                continue
            if any(not any(layer[1][x] for layer in wall_layers) for x in range(left, left + room["width"])):
                continue
            offset = host_offset[0] + left, host_offset[1] + 1 - door[1]
            candidate_bounds = _bounds(room, offset)
            candidate_left, candidate_top, candidate_right, candidate_bottom = candidate_bounds
            if any(candidate_left <= x + original_min[0] < candidate_right
                   and candidate_top <= y + original_min[1] < candidate_bottom for x, y in entrances):
                continue
            if any(_bounds_overlap(candidate_bounds, other) for index, other in enumerate(bounds) if index != host_index):
                continue
            options.append((host_index, target))
    if not options:
        return None
    host_index, target = random.choice(options)
    return compose_secret_room(floor, placements, connections, host_index, target, room, door)
