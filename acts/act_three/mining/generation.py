import random
from collections import Counter
from math import ceil
from pathlib import Path

from acts.act_three.crate_generation import _room_edges
from acts.act_three.enemies.generation import enemy_spawn_cells
from acts.act_three.mining.catalog import ORE_TYPES
from acts.act_three.mining.settings import ORE_CELLS_PER_VEIN, ORE_MAXIMUM_PER_ROOM, ORE_MINIMUM_SPACING, ORE_SPAWN_SETTINGS
from acts.act_three.npcs import get_npc_cells
from acts.act_three.spawn_regions import inside_region, reserved_spawn_positions, room_entrances, spawn_regions
from acts.act_three.world_geometry import reachable_cells
from systems.grid_geometry import can_reach_adjacent_cell


CARDINAL_STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def _has_local_bypass(floor, cell, reachable):
    x, y = cell
    dungeon_map, barriers = floor["map"], floor["barriers"]
    neighbors = {
        (x + dx, y + dy) for dx, dy in CARDINAL_STEPS
        if (x + dx, y + dy) in reachable
        and can_reach_adjacent_cell(dungeon_map, cell, (x + dx, y + dy), barriers)
    }
    if not neighbors:
        return False

    visited = {next(iter(neighbors))}
    pending = list(visited)
    while pending and not neighbors <= visited:
        origin = pending.pop()
        for dx, dy in CARDINAL_STEPS:
            target = (origin[0] + dx, origin[1] + dy)
            if target == cell or target in visited or target not in reachable:
                continue
            if abs(target[0] - x) > 1 or abs(target[1] - y) > 1:
                continue
            if can_reach_adjacent_cell(dungeon_map, origin, target, barriers):
                visited.add(target)
                pending.append(target)
    return neighbors <= visited


def _mining_access(floor, cell, reachable):
    x, y = cell
    return any(
        neighbor in reachable and can_reach_adjacent_cell(floor["map"], neighbor, cell, floor["barriers"], target_must_be_walkable=False)
        for neighbor in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
    )


def _room_space(floor, cell, open_cells):
    x, y = cell
    for left in range(x - 2, x + 1):
        for top in range(y - 2, y + 1):
            patch = {(column, row) for column in range(left, left + 3) for row in range(top, top + 3)}
            if not patch <= open_cells:
                continue
            if all(
                can_reach_adjacent_cell(floor["map"], origin, target, floor["barriers"])
                for origin in patch
                for target in ((origin[0] + 1, origin[1]), (origin[0], origin[1] + 1))
                if target in patch
            ):
                return True
    return False


def populate_act_three_ores(floor, act_floor):
    populate_ores(floor, ORE_SPAWN_SETTINGS.get(act_floor))


def populate_ores(floor, targets, *, allow_room_interior=False):
    if targets is None:
        return
    regions = [region for region in spawn_regions(floor) if region.get("ore_spawn_mode", region["enabled"]) and not Path(region.get("source_path", "")).name.startswith("corridor_")]
    if not regions:
        return
    ground = {
        (x, y)
        for y, row in enumerate(floor["tile_layers"].get("Ground", []))
        for x, gid in enumerate(row)
        if gid and floor["map"][y][x] == "."
    }
    occupied = reserved_spawn_positions(floor) | set(floor.get("trial_safe_cells", ())) | set(floor["torches"])
    for enemy in floor["enemies"]:
        occupied.update(enemy_spawn_cells(enemy["type"], enemy["position"]))
    for npc in floor.get("npcs", []):
        for x, y in get_npc_cells(npc):
            occupied.update(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
    for x, y in room_entrances(floor):
        occupied.update((x + dx, y + dy) for dx in range(-2, 3) for dy in range(-2, 3))
    for name, layer in floor["tile_layers"].items():
        if name.split("_", 1)[0] not in ("Ground", "GroundDetails"):
            occupied.update((x, y) for y, row in enumerate(layer) for x, gid in enumerate(row) if gid)

    ores = floor.setdefault("ores", [])
    blocked = {item["position"] for item in (*floor["breakable_crates"], *floor["chests"])}
    reachable = reachable_cells(floor["map"], floor["player_start"], floor["barriers"], blocked=blocked)
    open_ground = reachable & ground
    protected_veins = [ore["position"] for ore in ores if ore["stage"] < 3 and _mining_access(floor, ore["position"], reachable)]
    accessible_veins = set(protected_veins)
    missing = Counter(targets) - Counter(
        ore["type"] for ore in ores if ore["position"] in accessible_veins
    )
    available = []
    for region in regions:
        allowed = region.get("ore_types") or tuple(targets)
        unknown = set(allowed) - ORE_TYPES.keys()
        if unknown:
            raise ValueError(f"Unknown ore types in {region.get('source_path', 'map')}: {sorted(unknown)}")
        allowed = tuple(name for name in allowed if name in missing)
        if not allowed:
            continue
        cells = {cell for cell in ground if inside_region(cell, region)}
        limit = region.get("ore_count")
        if limit is None:
            limit = min(ORE_MAXIMUM_PER_ROOM, ceil(len(cells) / ORE_CELLS_PER_VEIN))
        if limit < 0:
            raise ValueError("ore_count cannot be negative")
        capacity = limit - sum(inside_region(ore["position"], region) and ore["stage"] < 3 for ore in ores)
        edges = _room_edges(cells)
        candidates = sorted((edges & reachable) - occupied)
        random.shuffle(candidates)
        if allow_room_interior:
            interior = sorted(((cells - edges) & reachable) - occupied)
            random.shuffle(interior)
            candidates = interior + candidates
        if capacity > 0 and candidates:
            available.append([region, allowed, capacity, candidates])

    while missing and available:
        index = random.randrange(len(available))
        region, allowed, capacity, candidates = available[index]
        needed = [name for name in allowed if name in missing]
        if not needed:
            available.pop(index)
            continue
        placed = False
        while candidates:
            cell = candidates.pop()
            if not _room_space(floor, cell, open_ground):
                continue
            if any(abs(cell[0] - ore["position"][0]) + abs(cell[1] - ore["position"][1]) < ORE_MINIMUM_SPACING for ore in ores):
                continue
            if not _has_local_bypass(floor, cell, reachable):
                continue
            ore_type = min(needed, key=lambda name: (targets[name] - missing[name], -missing[name]))
            ores.append({"type": ore_type, "position": cell, "stage": 0})
            protected_veins.append(cell)
            x, y = cell
            row = floor["map"][y]
            floor["map"][y] = row[:x] + "#" + row[x + 1:]
            missing[ore_type] -= 1
            if not missing[ore_type]:
                del missing[ore_type]
            reachable.remove(cell)
            open_ground.remove(cell)
            available[index][2] -= 1
            placed = True
            break
        if not placed or capacity == 1:
            available.pop(index)

    for ore_type, amount in missing.items():
        veins = [ore for ore in ores if ore["type"] == ore_type and ore["position"] in protected_veins]
        if not veins:
            continue
        random.shuffle(veins)
        for index in range(amount):
            ore = veins[index % len(veins)]
            ore["chunks_remaining"] = ore.get("chunks_remaining", 1) + 1
