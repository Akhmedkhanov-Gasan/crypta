from functools import lru_cache

import pygame

from presentation.layout import ACT_THREE_TILE_SIZE
_TILED_FLIP_HORIZONTAL = 0x80000000
_TILED_FLIP_VERTICAL = 0x40000000
_TILED_FLIP_MASK = (
    _TILED_FLIP_HORIZONTAL
    | _TILED_FLIP_VERTICAL
)
_TILE_VARIANTS = {}


def _tile_for_gid(tiles, gid, animations=None, current_time=0):
    flip_flags = gid & _TILED_FLIP_MASK
    base_gid = gid & ~_TILED_FLIP_MASK
    frames = (animations or {}).get(base_gid)
    if frames:
        phase = current_time % frames[-1][0]
        for end_time, frame_gid in frames:
            if phase < end_time:
                base_gid = frame_gid
                break
    tile = tiles.get(base_gid)

    if tile is None or not flip_flags:
        return tile

    key = (id(tile), flip_flags)
    variant = _TILE_VARIANTS.get(key)

    if variant is None:
        variant = pygame.transform.flip(
            tile,
            bool(flip_flags & _TILED_FLIP_HORIZONTAL),
            bool(flip_flags & _TILED_FLIP_VERTICAL),
        )
        _TILE_VARIANTS[key] = variant

    return variant


def _layer_number(layer_name):
    suffix = layer_name.rsplit("_", 1)[-1]
    return int(suffix) if suffix.isdigit() else 0


def layer_names_by_prefix(floor, *prefixes):
    ordered_names = []

    for prefix in prefixes:
        matching_names = [
            layer_name
            for layer_name in floor.tile_layers
            if (
                layer_name == prefix
                or layer_name.startswith(f"{prefix}_")
            )
        ]

        if prefix in ("WallsBack", "GroundDetails", "secret_room_GroundDetails"):
            matching_names.sort(
                key=_layer_number,
                reverse=True,
            )

        ordered_names.extend(matching_names)

    return tuple(ordered_names)


def draw_tile_layers(
    surface,
    floor,
    assets,
    layer_names,
    first_column,
    first_row,
    last_column,
    last_row,
    camera_x,
    camera_y,
    current_time=None,
    *,
    cell_filter=None,
):
    tiles = assets.get("tmx_tiles", {})
    animations = assets.get("tmx_animations", {})
    if current_time is None:
        current_time = pygame.time.get_ticks()

    for layer_name in layer_names:
        layer = floor.tile_layers.get(layer_name, [])

        for row in range(first_row, min(last_row, len(layer))):
            row_data = layer[row]

            for column in range(
                first_column,
                min(last_column, len(row_data)),
            ):
                if cell_filter is not None and not cell_filter(layer_name, column, row):
                    continue
                tile = _tile_for_gid(
                    tiles,
                    row_data[column],
                    animations,
                    current_time,
                )
                if tile is None:
                    continue

                surface.blit(
                    tile,
                    (
                        column * ACT_THREE_TILE_SIZE - camera_x,
                        row * ACT_THREE_TILE_SIZE - camera_y,
                    ),
                )


@lru_cache(maxsize=16)
def _room_boundary_connections(regions, barriers):
    edges = set()
    for left, top, right, bottom in regions:
        for y in range(top, bottom):
            edges.add(((left - 1, y), (left, y)))
            edges.add(((right - 1, y), (right, y)))
        for x in range(left, right):
            edges.add(((x, top - 1), (x, top)))
            edges.add(((x, bottom - 1), (x, bottom)))
    return tuple(edge for edge in edges if edge not in barriers
                 and all(any(left <= x < right and top <= y < bottom
                             for left, top, right, bottom in regions) for x, y in edge))


def passage_wall_cells(floor):
    regions = tuple((region["left"], region["top"], region["right"], region["bottom"])
                    for region in floor.act_three_room_regions)
    connections = _room_boundary_connections(regions, frozenset(floor.barriers))
    cells = set()
    for first, second in connections:
        if any(not (0 <= y < len(floor.map) and 0 <= x < len(floor.map[y]) and floor.map[y][x] == ".")
               for x, y in (first, second)):
            continue
        dx, dy = second[0] - first[0], second[1] - first[1]
        if abs(dx) + abs(dy) != 1:
            continue
        cells.update((first, second, (first[0] - dx, first[1] - dy), (second[0] + dx, second[1] + dy)))
    return {cell for cell in cells
            if 0 <= cell[1] < len(floor.map) and 0 <= cell[0] < len(floor.map[cell[1]])
            and floor.map[cell[1]][cell[0]] == "."}


_TILE_SHADOWS = {}


def _tile_shadow(tile, opacity):
    key = (id(tile), opacity)
    shadow = _TILE_SHADOWS.get(key)

    if shadow is None:
        shadow = tile.copy()
        shadow.fill(
            (0, 0, 0, opacity),
            special_flags=pygame.BLEND_RGBA_MULT,
        )
        _TILE_SHADOWS[key] = shadow

    return shadow


def draw_tile_layer_shadows(
    surface,
    floor,
    assets,
    layer_names,
    first_column,
    first_row,
    last_column,
    last_row,
    camera_x,
    camera_y,
):
    tiles = assets.get("tmx_tiles", {})

    shadow_passes = (
        (7, 11, 55),
        (3, 6, 110),
    )

    for offset_x, offset_y, opacity in shadow_passes:
        for layer_name in layer_names:
            layer = floor.tile_layers.get(layer_name, [])

            for row in range(
                first_row,
                min(last_row, len(layer)),
            ):
                row_data = layer[row]

                for column in range(
                    first_column,
                    min(last_column, len(row_data)),
                ):
                    tile = _tile_for_gid(
                        tiles,
                        row_data[column],
                    )

                    if tile is None:
                        continue

                    surface.blit(
                        _tile_shadow(tile, opacity),
                        (
                            column * ACT_THREE_TILE_SIZE
                            - camera_x
                            + offset_x,
                            row * ACT_THREE_TILE_SIZE
                            - camera_y
                            + offset_y,
                        ),
                    )


@lru_cache(maxsize=4)
def _foreground_fade_mask(tile_size):
    inner_radius = round(tile_size * 0.55)
    outer_radius = round(tile_size * 1.6)
    size = outer_radius * 2 + 2
    center = (outer_radius + 1, outer_radius + 1)
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    mask.fill((255, 255, 255, 255))

    radius_span = max(1, outer_radius - inner_radius)

    for radius in range(outer_radius, inner_radius, -1):
        progress = (outer_radius - radius) / radius_span
        progress = progress * progress * (3 - 2 * progress)
        alpha = round(255 - 183 * progress)

        pygame.draw.circle(
            mask,
            (255, 255, 255, alpha),
            center,
            radius,
        )

    pygame.draw.circle(
        mask,
        (255, 255, 255, 72),
        center,
        inner_radius,
    )

    return mask


def _foreground_overlaps_player(
    foreground,
    player_sprite,
    player_position,
):
    player_rectangle = player_sprite.get_rect(
        topleft=(
            round(player_position[0]),
            round(player_position[1]),
        )
    )
    overlap_rectangle = player_rectangle.clip(
        foreground.get_rect()
    )

    if (
        overlap_rectangle.width <= 0
        or overlap_rectangle.height <= 0
    ):
        return False

    sprite_rectangle = pygame.Rect(
        overlap_rectangle.x - player_rectangle.x,
        overlap_rectangle.y - player_rectangle.y,
        overlap_rectangle.width,
        overlap_rectangle.height,
    )
    foreground_crop = foreground.subsurface(
        overlap_rectangle
    )
    player_crop = player_sprite.subsurface(
        sprite_rectangle
    )
    foreground_mask = pygame.mask.from_surface(
        foreground_crop,
        16,
    )
    player_mask = pygame.mask.from_surface(
        player_crop,
        1,
    )

    return (
        foreground_mask.overlap(player_mask, (0, 0))
        is not None
    )


def draw_fading_foreground_layers(
    surface,
    floor,
    assets,
    layer_names,
    first_column,
    first_row,
    last_column,
    last_row,
    camera_x,
    camera_y,
    player_sprite,
    player_position,
):
    foreground = pygame.Surface(
        surface.get_size(),
        pygame.SRCALPHA,
    )
    passage_cells = passage_wall_cells(floor)

    draw_tile_layers(
        foreground,
        floor,
        assets,
        layer_names,
        first_column,
        first_row,
        last_column,
        last_row,
        camera_x,
        camera_y,
        cell_filter=lambda name, column, row: not (
            (name == "WallsFront" or name.startswith("WallsFront_"))
            and (column, row) in passage_cells
        ),
    )

    if not _foreground_overlaps_player(
        foreground,
        player_sprite,
        player_position,
    ):
        surface.blit(foreground, (0, 0))
        return foreground

    mask = _foreground_fade_mask(ACT_THREE_TILE_SIZE)
    player_center = (
        round(player_position[0] + ACT_THREE_TILE_SIZE / 2),
        round(player_position[1] + ACT_THREE_TILE_SIZE / 2),
    )

    foreground.blit(
        mask,
        (
            player_center[0] - mask.get_width() // 2,
            player_center[1] - mask.get_height() // 2,
        ),
        special_flags=pygame.BLEND_RGBA_MULT,
    )

    surface.blit(foreground, (0, 0))
    return foreground
