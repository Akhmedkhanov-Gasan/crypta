from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import resource_store as resources

from enemies import ENEMY_TYPES
from acts.act_three.npcs import NPC_FOOTPRINTS, get_npc_cells
from acts.act_three.mining.world import build_ores
from acts.act_three.tile_catalog import normalize_tile_layers
from acts.act_three.environment_objects import extract_breakable_environment_objects


def _csv_layer(layer, width, height):
    data = layer.find("data")
    if data is None or data.get("encoding") != "csv":
        raise ValueError("TMX layers must use CSV encoding")
    values = [
        int(value.strip())
        for value in (data.text or "").split(",")
        if value.strip()
    ]
    if len(values) != width * height:
        raise ValueError(f"Invalid TMX layer dimensions: {layer.get('name', '')}")
    return [values[row * width : (row + 1) * width] for row in range(height)]


def _entity_name_from_text(name):
    return re.sub(r"[^a-z0-9_]", "_", name.lower()).strip("_")


def _entity_name(obj):
    return _entity_name_from_text(obj.get("name", ""))


def _position(obj, tile_size):
    return (
        int(float(obj.get("x", 0)) // tile_size),
        int(float(obj.get("y", 0)) // tile_size),
    )


def _properties(obj):
    return {
        prop.get("name", ""): prop.get("value", "")
        for prop in obj.findall("./properties/property")
    }


def _optional_int(properties, name):
    value = properties.get(name)

    if value in (None, ""):
        return None

    return int(value)


def _encounter_zone(obj, tile_size):
    x = float(obj.get("x", 0))
    y = float(obj.get("y", 0))
    width = float(obj.get("width", 0))
    height = float(obj.get("height", 0))

    if width <= 0 or height <= 0:
        return None

    properties = _properties(obj)

    return {
        "left": math.floor(x / tile_size),
        "top": math.floor(y / tile_size),
        "right": math.ceil((x + width) / tile_size),
        "bottom": math.ceil((y + height) / tile_size),
        "min_enemies": _optional_int(
            properties,
            "min_enemies",
        ),
        "max_enemies": _optional_int(
            properties,
            "max_enemies",
        ),
        "enemy_types": tuple(
            enemy_type.strip()
            for enemy_type in properties.get(
                "enemy_types",
                "",
            ).split(",")
            if enemy_type.strip()
        ),
    }

def _connector_direction(
    name,
    position,
    width,
    height,
    explicit_direction,
):
    if explicit_direction:
        return explicit_direction.lower()

    normalized_name = _entity_name_from_text(name)
    for direction in ("north", "south", "east", "west"):
        if direction in normalized_name.split("_"):
            return direction

    column, row = position
    if row == 0:
        return "north"
    if row == height - 1:
        return "south"
    if column == 0:
        return "west"
    if column == width - 1:
        return "east"
    return ""


def _connector_width(obj, direction, properties, tile_size):
    if properties.get("width"):
        return max(1, int(properties["width"]))

    object_width = float(obj.get("width", 0))
    object_height = float(obj.get("height", 0))
    pixel_span = (
        object_width
        if direction in ("north", "south")
        else object_height
    )
    return max(1, round(pixel_span / tile_size))


def _blocked(column, row, rectangles, tile_size):
    left = column * tile_size
    top = row * tile_size
    right = left + tile_size
    bottom = top + tile_size
    return any(
        left < x + width
        and right > x
        and top < y + height
        and bottom > y
        for x, y, width, height in rectangles
    )


def _edge(first, second):
    return tuple(sorted((first, second)))


def _overlaps(start, end, other_start, other_end):
    return start < other_end and end > other_start


def _barrier_edges(rectangles, width, height, tile_size):
    """Convert thin Tiled rectangles into forbidden grid transitions."""
    edges = set()

    snap_tolerance = tile_size / 4
    for x, y, rectangle_width, rectangle_height in rectangles:
        if rectangle_height >= rectangle_width:
            center_x = x + rectangle_width / 2
            boundary_column = round(center_x / tile_size)
            boundary_x = boundary_column * tile_size
            if (
                0 <= boundary_column <= width
                and abs(center_x - boundary_x) <= snap_tolerance
            ):
                for row in range(height):
                    if _overlaps(
                        row * tile_size,
                        (row + 1) * tile_size,
                        y,
                        y + rectangle_height,
                    ):
                        edges.add(
                            _edge(
                                (boundary_column - 1, row),
                                (boundary_column, row),
                            )
                        )

        if rectangle_width >= rectangle_height:
            center_y = y + rectangle_height / 2
            boundary_row = round(center_y / tile_size)
            boundary_y = boundary_row * tile_size
            if (
                0 <= boundary_row <= height
                and abs(center_y - boundary_y) <= snap_tolerance
            ):
                for column in range(width):
                    if _overlaps(
                        column * tile_size,
                        (column + 1) * tile_size,
                        x,
                        x + rectangle_width,
                    ):
                        edges.add(
                            _edge(
                                (column, boundary_row - 1),
                                (column, boundary_row),
                            )
                        )

    return edges


def load_tmx_floor(path):
    path = Path(path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    root = resources.load_xml(path).getroot()
    width = int(root.get("width", 0))
    height = int(root.get("height", 0))
    tile_size = int(root.get("tilewidth", 32))
    if width <= 0 or height <= 0 or tile_size != int(root.get("tileheight", tile_size)):
        raise ValueError(f"Act Three requires a finite map with square tiles: {path}")
    layers = {
        layer.get("name", ""): _csv_layer(layer, width, height)
        for layer in root.findall("layer")
    }
    normalize_tile_layers(layers, root, path)
    breakable_crates = extract_breakable_environment_objects(layers)
    map_properties = _properties(root)
    blocked_rectangles = []
    barrier_rectangles = []
    entities = []
    connectors = []
    encounter_zones = []
    for group in root.findall("objectgroup"):
        group_name = group.get("name", "").lower()
        for obj in group.findall("object"):
            if group_name in ("blocked", "collision"):
                blocked_rectangles.append(
                    (
                        float(obj.get("x", 0)),
                        float(obj.get("y", 0)),
                        float(obj.get("width", 0)),
                        float(obj.get("height", 0)),
                    )
                )
            elif group_name == "barriers":
                barrier_rectangles.append(
                    (
                        float(obj.get("x", 0)),
                        float(obj.get("y", 0)),
                        float(obj.get("width", 0)),
                        float(obj.get("height", 0)),
                    )
                )
            elif group_name == "encounterzones":
                zone = _encounter_zone(obj, tile_size)

                if zone is not None:
                    encounter_zones.append(zone)
            elif group_name in ("entities", "enemies", "npcs", "ores"):
                entities.append(
                    (
                        _entity_name(obj),
                        _position(obj, tile_size),
                        _properties(obj),
                    )
                )
            elif group_name == "connectors":
                name = _entity_name(obj)
                if name == "awaken_zone" or (name.startswith("column_") and name[7:].isdigit()):
                    continue
                if _entity_name(obj) in ("trial_door", "enter_zone", "player_start", "player_exit", "start_trial"):
                    entities.append((_entity_name(obj), _position(obj, tile_size), _properties(obj)))
                    continue
                properties = _properties(obj)
                position = _position(obj, tile_size)
                direction = _connector_direction(
                    obj.get("name", ""),
                    position,
                    width,
                    height,
                    properties.get("direction", ""),
                )
                connectors.append(
                    {
                        "name": _entity_name(obj),
                        "position": position,
                        "direction": direction,
                        "width": _connector_width(
                            obj,
                            direction,
                            properties,
                            tile_size,
                        ),
                    }
                )
    thin_barrier_rectangles = []

    for rectangle in barrier_rectangles:
        rectangle_width = rectangle[2]
        rectangle_height = rectangle[3]

        if min(rectangle_width, rectangle_height) <= tile_size / 4:
            thin_barrier_rectangles.append(rectangle)
        else:
            blocked_rectangles.append(rectangle)
    blocked_layer = layers.get("Blocked", [])
    dungeon_map = [
        [
            (
                "#"
                if (
                    _blocked(
                        column,
                        row,
                        blocked_rectangles,
                        tile_size,
                    )
                    or (
                        row < len(blocked_layer)
                        and column < len(blocked_layer[row])
                        and blocked_layer[row][column] != 0
                    )
                )
                else "."
            )
            for column in range(width)
        ]
        for row in range(height)
    ]
    barriers = _barrier_edges(
        thin_barrier_rectangles,
        width,
        height,
        tile_size,
    )
    by_name = {}
    for name, position, properties in entities:
        by_name.setdefault(name, []).append((position, properties))

    npcs = [
        {
            "type": npc_type,
            "position": position,
        }
        for npc_type in NPC_FOOTPRINTS
        for position, _ in by_name.get(npc_type, [])
    ]
    for npc in npcs:
        for column, row in get_npc_cells(npc):
            if not (
                0 <= row < height
                and 0 <= column < width
                and dungeon_map[row][column] == "."
            ):
                raise ValueError(
                    f"NPC requires free floor cells: {npc!r}"
                )
        for column, row in get_npc_cells(npc):
            dungeon_map[row][column] = "#"

    player_markers = (
        by_name.get("player_spawn")
        or by_name.get("spawn")
        or by_name.get("awakening_player")
    )
    player_start = (
        player_markers[0][0]
        if player_markers
        else None
    )
    fallback_stairs = next(
        (
            (column, row)
            for row in range(height - 1, -1, -1)
            for column in range(width - 1, -1, -1)
            if dungeon_map[row][column] == "."
        ),
        (1, 1),
    )
    stairs = by_name.get("stairs", [(fallback_stairs, {})])[0][0]
    chests = [
        {"position": position, "contains": props.get("contains", "gold")}
        for position, props in by_name.get("chest", [])
    ]
    chests.extend({"position": position, "contains": "gold", "requires_key": False, "appearance": "treasury"}
                  for position, _ in by_name.get("crypt_treasury_chest", []))
    if by_name.get("secret_slate_chest"):
        import random

        from acts.act_three.chest_generation import CHEST_LOOT

        chests.extend(
            {
                "position": position,
                "contains": random.choices(
                    [item for item, _ in CHEST_LOOT],
                    weights=[weight for _, weight in CHEST_LOOT],
                    k=1,
                )[0],
                "requires_key": False,
                "appearance": "secret_slate",
            }
            for position, _ in by_name["secret_slate_chest"]
        )
    torch_markers = (
            by_name.get("torch", [])
            + by_name.get("torches_v1", [])
    )
    torches = [
        position
        for position, _ in torch_markers
    ]
    torches.extend(
        (column, row)
        for name, layer in layers.items()
        if name == "Torches" or name.startswith("Torches_")
        for row, row_data in enumerate(layer)
        for column, gid in enumerate(row_data)
        if gid & 0x0FFFFFFF
    )
    torches = list(dict.fromkeys(torches))
    enemies = []

    for name, markers in by_name.items():
        if name in ENEMY_TYPES:
            enemy_type = name
        elif name == "enemy":
            enemy_type = None
        else:
            continue

        for position, properties in markers:
            marker_enemy_type = (
                    enemy_type
                    or properties.get("enemy_type")
                    or properties.get("name")
            )

            if marker_enemy_type not in ENEMY_TYPES:
                raise ValueError(
                    f"Unknown enemy type: {marker_enemy_type!r}"
                )

            enemies.append(
                {
                    "position": position,
                    "type": marker_enemy_type,
                    "boss_group": False,
                    "source_path": str(path),
                }
            )
    from acts.act_three.trials.assassin import build_trial

    shadow_step_trial = build_trial(
        by_name,
        width,
        height,
        dungeon_map,
    )
    potions = [position for position, _ in by_name.get("potion", [])]
    from acts.act_three.trials.archer import build_trial as build_piercing_trial

    piercing_trial = build_piercing_trial(by_name, width, height, dungeon_map)
    from acts.act_three.trials.berserker import build_trial as build_crushing_trial

    crushing_trial = build_crushing_trial(by_name, width, height, dungeon_map)
    from acts.act_three.trials.paladin import build_trial as build_shield_trial

    shield_trial = build_shield_trial(by_name, width, height, dungeon_map)
    from acts.act_three.trials.warlock import build_trial as build_curse_trial

    curse_trial = build_curse_trial(by_name, width, height, dungeon_map)
    from acts.act_three.trials.summoner import build_trial as build_summoner_trial

    water = set()
    for group in root.findall("objectgroup"):
        if group.get("name", "").lower() == "water":
            rectangles = [(float(obj.get("x", 0)), float(obj.get("y", 0)), float(obj.get("width", 0)), float(obj.get("height", 0))) for obj in group.findall("object")]
            water.update((x, y) for y in range(height) for x in range(width) if _blocked(x, y, rectangles, tile_size))
    summoner_trial = build_summoner_trial(by_name, width, height, dungeon_map, water)
    trial_doors = by_name.get("trial_door", [])
    trial_entrance = trial_doors[0][0] if trial_doors else None
    if shield_trial is not None:
        trial_entrance = shield_trial["door"]
    ores = build_ores(by_name, dungeon_map)
    from acts.act_three.enemies.lantern_warden.encounter import build_encounter

    lantern_encounter = build_encounter(root, tile_size, width, height, by_name, connectors)
    from acts.act_three.rune_master.trial_map import build_trial as build_rune_trial

    rune_trial = build_rune_trial(by_name, width, height, dungeon_map, connectors)
    return {
        "confessor_position": next((position for position, _ in by_name.get("prisoner_confessor", [])), None),
        "boss_corpse": next((position for position, _ in by_name.get("boss_corpse", [])), None),
        "treasury_chest": next((position for position, _ in by_name.get("crypt_treasury_chest", [])), None),
        "merchant_bodies": [position for index in range(1, 5) for position, _ in by_name.get(f"body_{index:02d}", [])],
        "rune_trial": rune_trial,
        "trader_altar": next((position for position, _ in by_name.get("trader_altar", [])), None),
        "lantern_encounter": lantern_encounter,
        "enemy_spawn_mode": map_properties.get("enemy_spawn_mode", "false").lower() == "true",
        "ore_spawn_mode": map_properties.get("ore_spawn_mode", map_properties.get("enemy_spawn_mode", "false")).lower() == "true",
        "ore_types": tuple(value.strip() for value in map_properties.get("ore_types", "").split(",") if value.strip()),
        "ore_count": _optional_int(map_properties, "ore_count"),
        "map": ["".join(row) for row in dungeon_map],
        "trial_entrance": trial_entrance,
        "trial_safe_cells": {(x, y) for y in range(height) for x in range(width)} if trial_entrance is not None else set(),
        "shadow_step_trial": shadow_step_trial,
        "piercing_trial": piercing_trial,
        "crushing_trial": crushing_trial,
        "shield_trial": shield_trial,
        "curse_trial": curse_trial,
        "summoner_trial": summoner_trial,
        "player_start": player_start,
        "enemies": enemies,
        "chests": chests,
        "secret_room_markers": [
            position for name in ("secet_room", "secret_room")
            for position, _ in by_name.get(name, [])
        ] + [
            item["position"] for item in connectors
            if item["name"] in ("secet_room", "secret_room")
        ],
        "breakable_crates": breakable_crates,
        "potions": potions,
        "torches": torches,
        "npcs": npcs,
        "ores": ores,
        "tile_layers": layers,
        "barriers": barriers,
        "connectors": connectors,
        "encounter_zones": encounter_zones,
        "width": width,
        "height": height,
        "tile_size": tile_size,
        "source_path": str(path),
        "stairs": stairs,
        "boss_door": None,
        "boss_room": None,
        "boss_columns": [],
        "boss_emitters": [],
        "seal_boss_door_during_fight": False,
        "visual_seed": 1,
    }
