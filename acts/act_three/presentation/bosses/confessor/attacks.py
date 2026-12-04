import math

import pygame

from acts.act_three.presentation.bosses.confessor.art import curve, dust, ribbon
from presentation.layout import ACT_THREE_TILE_SIZE


def draw_telegraph(layer, center, size, now, seed, kind):
    count = 3 if kind == "claws" else 4 if kind == "vortex" else 5
    rotation = now / 1700 if kind == "vortex" else 0
    for index in range(count):
        angle = index * math.tau / count + seed + rotation
        sway = math.sin(now / 480 + index + seed) * .08
        outer = pygame.Vector2(center) + pygame.Vector2(math.cos(angle), math.sin(angle) * .7) * size * .46
        inner = pygame.Vector2(center) + pygame.Vector2(math.cos(angle + .5), math.sin(angle + .5) * .7) * size * .18
        points = curve((outer, outer + (size * sway, -size * .16),
                        inner + (-size * sway, size * .12), inner))
        ribbon(layer, points, size * .08, (48, 23, 47, 90))
        ribbon(layer, points, size * .022, (165, 102, 127, round(155 + 55 * math.sin(now / 150 + seed))))
    dust(layer, center, size * .58, now, seed, count=8, intensity=.7)


def draw_impact(layer, context, impact, now):
    if impact is None:
        return
    progress = (now - impact["at"]) / 950
    if not 0 <= progress < 1:
        return
    size = ACT_THREE_TILE_SIZE
    alpha = round(230 * (1 - progress) ** 1.4)
    if impact["mode"] == "claws":
        origin = ((impact["origin"][0] + .5) * size - context.camera_x,
                  (impact["origin"][1] + .5) * size - context.camera_y)
        direction = {"down": math.pi / 2, "up": -math.pi / 2,
                     "left": math.pi, "right": 0}[impact["direction"]]
        for claw in range(3):
            swing = max(0, min(1, (progress - claw * .065) * 3.7))
            if swing <= 0:
                continue
            points = []
            for step in range(33):
                t = step / 32
                angle = direction - 1.2 + t * 2.5 * swing
                radius = size * (.83 + claw * .22 + math.sin(t * math.pi) * .12)
                points.append((origin[0] + math.cos(angle) * radius,
                               origin[1] + math.sin(angle) * radius * .8))
            ribbon(layer, points, size * .24, (21, 12, 30, alpha // 2))
            ribbon(layer, points, size * .105, (83, 44, 75, alpha))
            ribbon(layer, points, size * .028, (196, 147, 160, alpha))
    for index, cell in enumerate(impact["cells"]):
        center = ((cell[0] + .5) * size - context.camera_x,
                  (cell[1] + .65) * size - context.camera_y)
        if impact["mode"] == "grasp":
            rise = math.sin(min(1, progress * 1.35) * math.pi) * size
            for finger in range(4):
                side = (finger - 1.5) * .17
                start = (center[0] + side * size, center[1] + size * .08)
                end = (center[0] + side * size * .35, center[1] - rise * (.5 + finger % 2 * .15))
                points = curve((start, (start[0] + side * size, start[1] - rise * .45),
                                (end[0] + side * size, end[1] - rise * .34), end))
                ribbon(layer, points, size * .13, (18, 10, 27, alpha))
                ribbon(layer, points, size * .045, (103, 63, 94, alpha))
                ribbon(layer, points, size * .012, (175, 128, 146, alpha // 2))
        elif impact["mode"] == "vortex":
            for arm in range(4):
                points = []
                for step in range(33):
                    t = step / 32
                    angle = arm * math.tau / 4 + t * 4.5 - progress * 5
                    radius = size * (.05 + t * .52) * (1 - progress * .2)
                    points.append((center[0] + math.cos(angle) * radius,
                                   center[1] + math.sin(angle) * radius * .65 - math.sin(progress * math.pi) * size * t * .35))
                ribbon(layer, points, size * .15, (20, 12, 31, alpha))
                ribbon(layer, points, size * .055, (90, 47, 85, alpha))
                ribbon(layer, points, size * .012, (161, 109, 139, alpha // 2))
        dust(layer, center, size * (1 + progress * .6), now, index * 17,
             count=18, intensity=(1 - progress) * 1.6)
