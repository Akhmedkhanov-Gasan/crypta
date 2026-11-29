import pygame
import resource_store as resources

from acts.act_three.items.fire_scorches import FIRE_SCORCH_VARIANTS
from presentation.layout import ACT_THREE_TILE_SIZE


def load_fire_scorches(root):
    sprites = []
    for name in FIRE_SCORCH_VARIANTS:
        sprite = resources.load_image(root / f"{name}.png").convert_alpha()
        sprite.set_alpha(195)
        sprites.extend(pygame.transform.rotate(sprite, angle) for angle in (0, 90, 180, 270))
    return tuple(sprites)


def draw_fire_scorches(context, assets):
    sprites = assets["act_three_fire_scorch_sprites"]
    for (column, row), variant in context.floor.act_three_fire_scorches.items():
        if (column, row) not in context.floor.explored_cells:
            continue
        if not (context.first_column <= column <= context.last_column
                and context.first_row <= row <= context.last_row):
            continue
        context.view_surface.blit(sprites[variant], (
            column * ACT_THREE_TILE_SIZE - context.camera_x,
            row * ACT_THREE_TILE_SIZE - context.camera_y,
        ))
