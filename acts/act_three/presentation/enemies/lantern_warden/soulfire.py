import math
from functools import lru_cache
from random import Random

from presentation.layout import ACT_THREE_TILE_SIZE


SOULFIRE_VARIANT_COUNT = 5


@lru_cache(maxsize=512)
def _flame_cycle(x, y, frame_count):
    rng = Random(f"{x}:{y}")
    frames = list(range(frame_count))
    rng.shuffle(frames)
    return tuple(frames), rng.randint(150, 210), rng.randrange(210)


def draw_soulfire(context, images, now):
    tile_size = ACT_THREE_TILE_SIZE
    for (x, y), turns in context.floor.lantern_warden_soulfire.items():
        if (x, y) not in context.floor.visible_cells:
            continue

        frames, frame_ms, offset = _flame_cycle(x, y, len(images))
        tick, elapsed = divmod(now + offset, frame_ms)
        variant = frames[tick % len(frames)]
        flicker = math.sin(now / 120 + x * 1.43 + y * 0.91)
        brightness = round((232 if turns == 1 else 249) + 6 * flicker)
        position = (x * tile_size - context.camera_x, y * tile_size - context.camera_y)
        blend = max(0, (elapsed - frame_ms + 55) / 55)
        image = images[variant].copy()
        image.set_alpha(round(brightness * (1 - blend)))
        context.view_surface.blit(image, position)
        if blend > 0:
            incoming = images[frames[(tick + 1) % len(frames)]].copy()
            incoming.set_alpha(round(brightness * blend))
            context.view_surface.blit(incoming, position)
