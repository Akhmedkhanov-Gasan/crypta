from collections import deque

from acts.act_three.hidden_passages.catalog import SERVICE_NAMES
from acts.act_three.hidden_passages.world import all_passages, register_location
from acts.act_three.npcs import get_npc_cells
from acts.act_three.spawn_regions import inside_region
from systems.grid_geometry import can_reach_adjacent_cell


PLACEMENT_VERSION = 3


def _neighbors(cell):
    x, y = cell
    return ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))


def _distances(floor, fixture, blocked):
    distances = {}
    for cell in fixture:
        for neighbor in _neighbors(cell):
            x, y = neighbor
            if (0 <= y < len(floor.map) and 0 <= x < len(floor.map[y])
                    and floor.map[y][x] == "." and neighbor not in blocked
                    and can_reach_adjacent_cell(floor.map, neighbor, cell, floor.barriers, target_must_be_walkable=False)):
                distances[neighbor] = 0
    pending = deque(sorted(distances))
    while pending:
        current = pending.popleft()
        for neighbor in _neighbors(current):
            if neighbor not in distances and neighbor not in blocked and can_reach_adjacent_cell(floor.map, current, neighbor, floor.barriers):
                distances[neighbor] = distances[current] + 1
                pending.append(neighbor)
    return distances


def _wall_candidates(floor, blocked):
    walls = set()
    excluded = set(floor.torches)
    excluded.update(item["wall"] for item in all_passages(floor))
    excluded.update(item["position"] for item in floor.secret_walls)
    excluded.update(item["position"] for item in floor.connectors)
    excluded.update(item.wall_position for item in floor.passages)
    for name, layer in floor.tile_layers.items():
        kind = name.split("_", 1)[0]
        if kind not in ("WallsBack", "DecorBack", "DecorFront", "WallsFront"):
            continue
        target = walls if kind in ("WallsBack", "WallsFront") else excluded
        target.update((x, y) for y, row in enumerate(layer) for x, gid in enumerate(row) if gid)
    result = []
    for x, y in sorted(walls - excluded):
        approach = x, y + 1
        if not (0 <= y < len(floor.map) - 1 and 0 < x < len(floor.map[y]) - 1):
            continue
        if (floor.map[y][x] != "#" or "#" not in (floor.map[y][x - 1], floor.map[y][x + 1])
                or floor.map[y + 1][x] != "."
                or approach in blocked or (y > 0 and floor.map[y - 1][x] == ".")):
            continue
        if can_reach_adjacent_cell(floor.map, approach, (x, y), floor.barriers, target_must_be_walkable=False):
            result.append((x, y))
    return result


def _groups(floor, fixtures, blocked):
    groups = {}
    for fixture_index, (kind, cells) in enumerate(fixtures):
        room = next((index for index, region in enumerate(floor.act_three_room_regions)
                     if all(inside_region(cell, region) for cell in cells)), None)
        key = ("room", room) if room is not None else ("fixture", fixture_index)
        region = floor.act_three_room_regions[room] if room is not None else None
        groups.setdefault(key, []).append((kind, cells, _distances(floor, cells, blocked), region))
    return list(groups.values())


def _in_room(wall, group):
    region = group[0][3]
    return region is None or (inside_region(wall, region) and inside_region((wall[0], wall[1] + 1), region))


def _wall_score(wall, group):
    approach = wall[0], wall[1] + 1
    distances = [item[2][approach] for item in group]
    return max(distances), sum(distances), wall


def _services(passage):
    return passage.get("services", [passage["location"].split(":")[2]])


def _retire(game_state, passage, replacement):
    passage["retired"] = True
    state = game_state.act_three
    state.passage_routes.pop(passage["location"], None)
    if state.passage_selection == passage["location"]:
        state.passage_selection = replacement["location"] if replacement is not None else next(iter(state.passage_routes), "confessor")
    state.passage_navigation = {}


def prepare_service_passages(game_state):
    floor = game_state.floor
    if floor.act_three_revisit is not None:
        return
    if not game_state.act_three.passage_tutorial_complete or floor.act_three_service_passages_prepared >= PLACEMENT_VERSION:
        return
    fixtures = [(npc["type"], get_npc_cells(npc)) for npc in floor.act_three_npcs if npc["type"] in SERVICE_NAMES]
    if floor.act_three_bloody_altar is not None:
        fixtures.append(("bloody_altar", {tuple(floor.act_three_bloody_altar["position"])}))
    blocked = {(item.column, item.row) for item in (*floor.chests, *floor.breakable_crates)}
    blocked.update(floor.torches)
    blocked.update(tuple(item["position"]) for item in floor.act_three_ores)
    existing = [item for item in floor.act_three_hidden_passages if item["location"].startswith("service:")]
    candidates = _wall_candidates(floor, blocked) if fixtures else []
    for group in _groups(floor, fixtures, blocked):
        kinds = list(dict.fromkeys(item[0] for item in group))
        available = [wall for wall in candidates if _in_room(wall, group)
                     and all((wall[0], wall[1] + 1) in item[2] for item in group)]
        previous = [point for point in existing if set(_services(point)).intersection(kinds)
                    and _in_room(point["wall"], group) and all(point["approach"] in item[2] for item in group)]
        walls = available + [point["wall"] for point in previous]
        if not walls:
            continue
        journey = game_state.act_three.passage_journey
        active_wall = journey.get("wall") if journey else None
        origin = game_state.act_three.passage_origin
        if origin is not None and origin[0] == game_state.floor_index:
            active_wall = origin[1]
        passage = min(previous, key=lambda point: (point["wall"] != active_wall, not point["opened"],
                      _wall_score(point["wall"], group)), default=None)
        if passage is None:
            if not available:
                continue
            wall = min(available, key=lambda cell: _wall_score(cell, group))
            passage = {
                "location": f"service:{game_state.floor_index}:{kinds[0]}:{wall[0]}:{wall[1]}",
                "wall": wall, "approach": (wall[0], wall[1] + 1),
                "revealed": True, "opened": False, "opening_at": -1,
            }
            floor.act_three_hidden_passages.append(passage)
        else:
            wall = passage["wall"]
        names = [SERVICE_NAMES[kind] for kind in kinds]
        passage.pop("retired", None)
        passage.update(services=kinds, name=" / ".join(names),
                       description="A hidden passage near: " + ", ".join(names) + ".")
        if passage["opened"]:
            register_location(game_state, passage)
        for point in previous:
            existing.remove(point)
            if point is not passage:
                _retire(game_state, point, passage)
        if wall in candidates:
            candidates.remove(wall)
    for point in existing:
        if not point.get("retired"):
            _retire(game_state, point, None)
    floor.act_three_service_passages_prepared = PLACEMENT_VERSION
