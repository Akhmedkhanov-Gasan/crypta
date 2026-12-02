import pygame
import resource_store as resources

from acts.act_three.presentation.items.throwables import THROW_FLIGHT_MS
from presentation.layout import ACT_THREE_TILE_SIZE


FIRE_VARIANTS = ("low_flames", "embers", "curling_flame")
FLAME_VARIANTS = ("standing", "crown", "forked")
_BLEND_STEPS = 4


def load_ground_fire_variants(root, names=FIRE_VARIANTS, opacity=255):
    variants = []
    for name in names:
        source = tuple(
            resources.load_image(root / name / f"{index:02}.png").convert_alpha().premul_alpha()
            for index in range(8)
        )
        if opacity < 255:
            for frame in source:
                frame.fill((opacity,) * 4, special_flags=pygame.BLEND_RGBA_MULT)
        frames = []
        for index, first in enumerate(source):
            following = source[(index + 1) % len(source)]
            for step in range(_BLEND_STEPS):
                weight = round(255 * step / _BLEND_STEPS)
                frame = first.copy()
                frame.fill((255 - weight,) * 4, special_flags=pygame.BLEND_RGBA_MULT)
                incoming = following.copy()
                incoming.fill((weight,) * 4, special_flags=pygame.BLEND_RGBA_MULT)
                frame.blit(incoming, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
                frames.append(frame)
        variants.append(tuple(frames))
        variants.append(tuple(pygame.transform.flip(frame, True, False) for frame in frames))
    return tuple(variants)


def draw_ground_fire(context, assets, current_time):
    variants = assets["act_three_ground_fire_variants"]
    flame_variants = assets["act_three_flame_tongue_variants"]
    drawn = set()
    for zone in sorted(context.floor.fire_zones, key=lambda value: getattr(value, "visual_scale", 1.0), reverse=True):
        ignition_delays = getattr(zone, "ignition_delays", {})
        scale = getattr(zone, "visual_scale", 1.0)
        for column, row in zone.cells:
            cell = column, row
            if cell not in context.floor.visible_cells or cell in drawn:
                continue
            elapsed = current_time - zone.created_at - ignition_delays.get(cell, THROW_FLIGHT_MS)
            if elapsed < 0:
                continue
            seed = (
                column * 73856093 ^ row * 19349663 ^ context.floor.visual_seed
                ^ zone.center[0] * 83492791 ^ zone.center[1] * 2654435761
            ) & 0xFFFFFFFF
            frames = variants[(seed >> 4) % len(variants)]
            frame_ms = 56 + (seed >> 12) % 5 * 3
            phase = elapsed // frame_ms + (seed >> 18) % len(frames)
            position = (
                column * ACT_THREE_TILE_SIZE - context.camera_x + seed % 5 - 2,
                row * ACT_THREE_TILE_SIZE - context.camera_y + (seed >> 8) % 3 - 1,
            )
            flames = flame_variants[(seed >> 11) % len(flame_variants)]
            flame_frame_ms = 44 + (seed >> 22) % 5 * 2
            flame_phase = elapsed // flame_frame_ms + (seed >> 5) % len(flames)
            sprites = (frames[phase % len(frames)], flames[flame_phase % len(flames)])
            if scale != 1:
                size = max(1, round(ACT_THREE_TILE_SIZE * scale))
                sprites = tuple(pygame.transform.smoothscale(sprite, (size, size)) for sprite in sprites)
                position = (position[0] + round((ACT_THREE_TILE_SIZE - size) / 2),
                            position[1] + round((ACT_THREE_TILE_SIZE - size) * 58 / 64))
            for sprite in sprites:
                context.view_surface.blit(sprite, position, special_flags=pygame.BLEND_PREMULTIPLIED)
            drawn.add(cell)
