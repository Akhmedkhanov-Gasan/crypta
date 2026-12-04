import math
from functools import lru_cache

import pygame


@lru_cache(maxsize=16)
def _curve_weights(steps):
    weights = []
    for index in range(steps + 1):
        t = index / steps
        u = 1 - t
        weights.append((u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3))
    return tuple(weights)


def curve(points, steps=18):
    a, b, c, d = points
    return [(a[0] * wa + b[0] * wb + c[0] * wc + d[0] * wd,
             a[1] * wa + b[1] * wb + c[1] * wc + d[1] * wd)
            for wa, wb, wc, wd in _curve_weights(steps)]


@lru_cache(maxsize=32)
def _taper_weights(count):
    return tuple(math.sin(math.pi * index / (count - 1)) ** .55 for index in range(count))


def ribbon(surface, centers, width, color, taper=True):
    if len(centers) < 2:
        return
    left, right = [], []
    last = len(centers) - 1
    weights = _taper_weights(len(centers)) if taper else None
    for index, point in enumerate(centers):
        before, after = centers[max(0, index - 1)], centers[min(last, index + 1)]
        dx, dy = after[0] - before[0], after[1] - before[1]
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        weight = weights[index] if taper else 1
        scale = max(.25, width * weight / 2) / length
        ox, oy = -dy * scale, dx * scale
        left.append((point[0] + ox, point[1] + oy))
        right.append((point[0] - ox, point[1] - oy))
    if len(left) > 1:
        pygame.draw.polygon(surface, color, left + right[::-1])


def dust(surface, center, size, elapsed, seed, count=16, intensity=1.0):
    for index in range(count):
        phase = (elapsed / (1400 + index * 47) + index * .618 + seed * .037) % 1
        angle = seed + index * 2.399
        drift = size * (.12 + phase * .43)
        x = center[0] + math.cos(angle + phase * .8) * drift
        y = center[1] + math.sin(angle) * drift * .36 - phase * size * .6
        alpha = round(math.sin(phase * math.pi) * 120 * intensity)
        alpha = max(0, min(255, alpha))
        radius = max(1, round(size * (.012 + (index % 4) * .004)))
        color = (135, 92, 116, alpha) if index % 5 == 0 else (28, 17, 33, alpha)
        pygame.draw.polygon(surface, color, ((x, y - radius * 2), (x + radius, y),
                                            (x, y + radius), (x - radius * 1.5, y)))
