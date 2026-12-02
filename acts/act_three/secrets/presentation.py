from functools import lru_cache

import pygame
import resource_store as resources

from presentation.layout import ACT_THREE_TILE_SIZE, PROJECT_ROOT
from acts.act_three.secrets.visibility import hidden_room_bounds


BREAK_FRAME_MS = 110


@lru_cache(maxsize=1)
def wall_frames():
    root = PROJECT_ROOT / "assets/maps/act_3/rooms/secrets/wall_secret"
    names = ("wall_secret_idle.png",) + tuple(
        f"wall_secret_break_{index:02}.png" for index in range(1, 8)
    )
    return tuple(
        pygame.transform.scale(
            resources.load_image(root / name).convert_alpha(),
            (ACT_THREE_TILE_SIZE, ACT_THREE_TILE_SIZE),
        )
        for name in names
    )


def draw_secret_walls(context, current_time):
    if not context.floor.secret_walls:
        return
    frames = wall_frames()
    for wall in context.floor.secret_walls:
        column, row = wall["position"]
        if not (context.first_column <= column < context.last_column
                and context.first_row <= row < context.last_row):
            continue
        index = 0
        if wall["started_at"] >= 0:
            index = min(7, 1 + max(0, current_time - wall["started_at"]) // BREAK_FRAME_MS)
        context.view_surface.blit(frames[index], (
            column * ACT_THREE_TILE_SIZE - context.camera_x,
            row * ACT_THREE_TILE_SIZE - context.camera_y,
        ))


def draw_secret_room_cover(context):
    for left, top, right, bottom in hidden_room_bounds(context.floor):
        context.view_surface.fill((0, 0, 0), pygame.Rect(
            left * ACT_THREE_TILE_SIZE - context.camera_x,
            top * ACT_THREE_TILE_SIZE - context.camera_y,
            (right - left) * ACT_THREE_TILE_SIZE,
            (bottom - top) * ACT_THREE_TILE_SIZE,
        ))
