from dataclasses import dataclass

import pygame

from presentation.camera import (
    PixelCamera,
    draw_pixel_camera_view,
    pixel_camera_screen_to_world,
    update_pixel_camera,
)
from presentation.layout import MAP_OFFSET_X, MAP_OFFSET_Y
from settings import BACKGROUND_COLOR, GAME_HEIGHT, GAME_WIDTH, TILE_SIZE


ACT_ONE_CAMERA_SCALE = 2

_CAMERA_RESPONSE_MS = 300

_DEAD_ZONE = (96, 96, 56, 40)

_VIEWPORT = pygame.Rect(
    0,
    0,
    GAME_WIDTH,
    GAME_HEIGHT,
)


@dataclass
class ActOneCamera(PixelCamera):
    zoom: int = ACT_ONE_CAMERA_SCALE
    cinematic_focus_active: bool = False


def update_act_one_camera(
    camera,
    dungeon_map,
    player_column,
    player_row,
    floor_index,
    current_time,
    player_offset=(0, 0),
    focus_offset_y=None,
    focus_position=None,
):
    world_size = (
        len(dungeon_map[0]) * TILE_SIZE,
        len(dungeon_map) * TILE_SIZE,
    )
    cinematic_focus = (
        focus_offset_y is not None
        or focus_position is not None
    )
    cinematic_ending = (
        camera.cinematic_focus_active
        and not cinematic_focus
    )
    camera.cinematic_focus_active = cinematic_focus

    player_focus = (
        focus_position
        if focus_position is not None
        else (
            player_column * TILE_SIZE
            + TILE_SIZE / 2
            + player_offset[0],
            player_row * TILE_SIZE
            + TILE_SIZE / 2
            + player_offset[1]
            + (
                focus_offset_y
                if focus_offset_y is not None
                else 0.0
            ),
        )
    )

    update_pixel_camera(
        camera,
        world_size,
        _VIEWPORT,
        player_focus,
        floor_index,
        current_time,
        (
            (0, 0)
            if cinematic_focus or cinematic_ending
            else _DEAD_ZONE
        ),
        response_ms=(
            280
            if cinematic_focus
            else 220
            if cinematic_ending
            else _CAMERA_RESPONSE_MS
        ),
        constrain_to_world=False,
    )


def draw_act_one_camera_view(screen, world_surface, camera):
    draw_pixel_camera_view(
        screen,
        world_surface,
        camera,
        _VIEWPORT,
        source_origin=(MAP_OFFSET_X, MAP_OFFSET_Y),
        background=BACKGROUND_COLOR,
    )


def get_act_one_cell_from_position(camera, position):
    if position is None:
        return None

    world_position = pixel_camera_screen_to_world(
        position,
        camera,
        _VIEWPORT,
    )
    if world_position is None:
        return None

    return (
        int(world_position[0] // TILE_SIZE),
        int(world_position[1] // TILE_SIZE),
    )


__all__ = [
    "ActOneCamera",
    "draw_act_one_camera_view",
    "get_act_one_cell_from_position",
    "update_act_one_camera",
]
