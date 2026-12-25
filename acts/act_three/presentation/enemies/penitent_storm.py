import math

import pygame

from acts.act_three.presentation.berserker.effect_brushes import mist
from presentation.layout import ACT_THREE_TILE_SIZE


IMPACT_MS = 400
SIZE = ACT_THREE_TILE_SIZE


def impact_strength(elapsed):
    return 1 - elapsed / 180 if 0 <= elapsed < 180 else 0


def draw_discharge(layer, center, direction, elapsed, seed, intensity=1):
    strength = impact_strength(elapsed) * intensity
    if not strength:
        return
    mist(layer, center, SIZE * .31, (80, 21, 28), strength * .75)
    side = pygame.Vector2(-direction.y, direction.x)
    flicker = elapsed // 36
    for sign in (-1, 1):
        tip = center + direction * SIZE * .19 + side * (sign * SIZE * .26) + (0, -SIZE * .27)
        points = [center]
        for joint in (1, 2, 3):
            phase = seed * 1.27 + sign * 2.4 + joint * 4.7 + flicker * 1.9
            jag = math.sin(phase) * SIZE * .11
            points.append(center.lerp(tip, joint / 4) + direction * jag)
        points.append(tip)
        pygame.draw.lines(layer, (71, 16, 25, round(182 * strength)), False, points, 4)
        pygame.draw.lines(layer, (179, 52, 60, round(233 * strength)), False, points, 2)
        pygame.draw.lines(layer, (221, 129, 113, round(193 * strength)), False, points[1:4])


def draw_ash(surface, position, now, strength):
    feet = pygame.Vector2(position) + (SIZE * .5, SIZE * .88)
    for index in range(5):
        phase = (now / (940 + index * 130) + index * .21) % 1
        drift = math.sin(index * 2.4 + phase * 3.6)
        point = feet + (drift * SIZE * (.18 + phase * .30), -phase * SIZE * .49)
        opacity = math.sin(phase * math.pi) * strength
        mist(surface, point, SIZE * .24, (20, 12, 17), opacity)
        mist(surface, point, SIZE * .13, (72, 28, 33), opacity * .63)
