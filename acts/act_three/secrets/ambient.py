from functools import lru_cache

import pygame

from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=1)
def _dust_surface():
    return pygame.Surface((64, 72), pygame.SRCALPHA)


def draw_wall_dust(context, current_time):
    for wall in context.floor.secret_walls:
        column, row = wall["position"]
        if wall["started_at"] >= 0 or (column, row) not in context.floor.visible_cells:
            continue
        if not (context.first_column <= column < context.last_column
                and context.first_row <= row < context.last_row):
            continue
        seed = column * 73856093 ^ row * 19349663 ^ context.floor.visual_seed
        period = 3700 + seed % 900
        burst, phase = divmod(current_time + seed % period, period)
        if phase >= 1730:
            continue
        dust = _dust_surface()
        dust.fill((0, 0, 0, 0))
        for index in range(3):
            age = (phase - index * 140) / 1000
            if not 0 <= age < 1.45:
                continue
            noise = (seed ^ burst * 83492791 ^ index * 2654435761) & 0xFFFFFFFF
            x = round(26 + noise % 13 + ((noise >> 8) % 5 - 2) * age)
            y = round(17 + (noise >> 12) % 17 + 10 * age + 13 * age * age)
            if y >= 69:
                continue
            fade = min(1, age / 0.1, (1.45 - age) / 0.35)
            alpha = round(190 * fade)
            width = 2 if index == 0 else 1
            shade = 104 + (noise >> 20) % 20
            pygame.draw.rect(dust, (25, 25, 27, alpha // 2), (x + 1, y + 1, width, 1))
            pygame.draw.rect(dust, (shade, shade - 3, shade - 8, alpha), (x, y, width, 1))
        scale = ACT_THREE_TILE_SIZE / 64
        context.view_surface.blit(
            pygame.transform.scale(dust, (ACT_THREE_TILE_SIZE, round(72 * scale))),
            (column * ACT_THREE_TILE_SIZE - context.camera_x,
             row * ACT_THREE_TILE_SIZE - context.camera_y),
        )
