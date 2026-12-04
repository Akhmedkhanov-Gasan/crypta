import math
import random
from functools import lru_cache

import pygame

from acts.act_three.presentation.bosses.confessor.art import ribbon
from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=16)
def _links(selected, base_map, barriers, kind):
    occupied = set(selected)
    barriers = set(barriers)
    offsets = ((1, 0), (0, 1), (1, 1), (-1, 1))
    if kind == "fractures":
        offsets += ((2, 0), (0, 2))
    result = []
    for x, y in selected:
        for dx, dy in offsets:
            target = x + dx, y + dy
            if target not in occupied:
                continue
            between = ((x + dx, y), (x, y + dy)) if dx and dy else ((x + dx // 2, y + dy // 2),)
            if any(base_map[cy][cx] == "#" for cx, cy in between):
                continue
            start = (x, y)
            steps = ((start, target),) if abs(dx) + abs(dy) == 1 else tuple(
                edge for middle in between for edge in ((start, middle), (middle, target)))
            if any(tuple(sorted(edge)) in barriers for edge in steps):
                continue
            result.append(((x, y), target))
    return tuple(result)


@lru_cache(maxsize=192)
def _bridge(size, dx, dy, seed, kind):
    span = size * 4
    surface = pygame.Surface((span, span), pygame.SRCALPHA)
    rng = random.Random(seed)
    start = pygame.Vector2(size, size)
    delta = pygame.Vector2(dx, dy) * size
    side = pygame.Vector2(-delta.y, delta.x).normalize()
    points = []
    for index in range(27):
        t = index / 26
        bend = math.sin(t * math.pi) * math.sin(t * 9 + seed) * size * .075
        bend += rng.uniform(-.025, .025) * size * math.sin(t * math.pi)
        points.append(start + delta * t + side * bend)
    if kind == "darkness":
        for width, color in ((1.03, (57, 29, 62, 30)), (.92, (26, 12, 35, 115)),
                             (.80, (15, 7, 25, 210)), (.67, (13, 7, 23, 240))):
            ribbon(surface, points, size * width, color, taper=False)
    else:
        narrow = .4 if abs(dx) + abs(dy) > 1 else 1.0
        for width, color in ((.24, (28, 13, 35, 70)), (.12, (85, 44, 73, 150)),
                             (.07, (8, 4, 16, 225)), (.022, (142, 76, 106, 135))):
            ribbon(surface, points, size * width * narrow, color, taper=False)
    for index in range(3, 25, 4):
        point = points[index]
        direction = -1 if index % 2 else 1
        thorn = point + side * size * direction * (.18 if kind == "darkness" else .10)
        pygame.draw.polygon(surface, (35, 16, 43, 100),
                            (point - delta.normalize() * size * .07, thorn,
                             point + delta.normalize() * size * .08))
    return surface


def draw_links(context, layer, encounter, kind):
    selected = tuple(sorted(encounter[kind]))
    if len(selected) < 2:
        return
    size = ACT_THREE_TILE_SIZE
    for start, end in _links(selected, encounter["base_map"], tuple(sorted(encounter["barriers"])), kind):
        seed = start[0] * 37 + start[1] * 71
        image = _bridge(size, end[0] - start[0], end[1] - start[1], seed % 8, kind)
        x = (start[0] + .5) * size - context.camera_x - size
        y = (start[1] + .60) * size - context.camera_y - size
        if layer.get_rect().colliderect(image.get_rect(topleft=(round(x), round(y)))):
            layer.blit(image, (round(x), round(y)))
