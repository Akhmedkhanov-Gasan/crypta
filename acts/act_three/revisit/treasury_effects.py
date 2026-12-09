import math
from functools import lru_cache

import pygame

from acts.act_three.revisit.treasury import trial_at
from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=1)
def _mist():
    image = pygame.Surface((96, 96), pygame.SRCALPHA)
    for radius in range(47, 0, -1):
        alpha = round(145 * (1 - radius / 48) ** 2)
        pygame.draw.circle(image, (53, 19, 42, alpha), (48, 48), radius)
    return image


def draw_seal(context, now):
    trial = trial_at(context.floor)
    if trial is None or trial["seal_started_at"] < 0:
        return
    elapsed = now - trial["seal_started_at"]
    if trial["phase"] == "active":
        opacity = min(1, elapsed / 450)
    else:
        released = now - trial["seal_released_at"]
        if not 0 <= released < 900:
            return
        opacity = (1 - released / 900) ** 2
    for cell in trial["gates"]:
        if cell not in context.floor.visible_cells:
            continue
        image = pygame.Surface((144, 180), pygame.SRCALPHA)
        for index in range(10):
            phase = now / 800 + index * 1.73
            x = 72 + math.sin(phase) * 15
            y = 91 + math.cos(phase * .8) * 24
            mist = pygame.transform.smoothscale(_mist(), (80, 120))
            mist.set_alpha(round(220 * opacity))
            image.blit(mist, mist.get_rect(center=(round(x), round(y))))
        for index in range(7):
            points = []
            for step in range(25):
                fraction = step / 24
                x = 72 + math.sin(fraction * math.pi) * math.sin(index * 1.91 + fraction * 5 + now / 1100) * 25
                y = 49 + fraction * 86
                points.append((round(x), round(y)))
            pygame.draw.lines(image, (19, 9, 22, round(180 * opacity)), False, points, 5)
            pygame.draw.aalines(image, (130, 53, 82, round(125 * opacity)), False, points)
        for mote in range(24):
            phase = (now / 1500 + mote / 24) % 1
            x = 72 + math.sin(mote * 2.399 + phase * 3) * (12 + mote % 4 * 5)
            y = 140 - phase * 100
            alpha = round(155 * opacity * math.sin(phase * math.pi))
            pygame.draw.circle(image, (160, 78, 102, alpha), (round(x), round(y)), 1)
        x = cell[0] * ACT_THREE_TILE_SIZE - context.camera_x + ACT_THREE_TILE_SIZE / 2
        y = cell[1] * ACT_THREE_TILE_SIZE - context.camera_y + ACT_THREE_TILE_SIZE / 2
        context.view_surface.blit(image, (round(x - 72), round(y - 90)))
