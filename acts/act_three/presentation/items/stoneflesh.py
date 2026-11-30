from functools import lru_cache
import math

import pygame

from acts.act_three.presentation.berserker.effect_brushes import crescent, mist, polygon, spark


_WARD = ((12, 20, 29), (54, 83, 101), (164, 193, 187))
_RUNE = (177, 175, 147)
_SIZE = (128, 144)
_CENTER = (64, 73)


def _point(angle, phase, swell=1.0):
    ripple = math.sin(angle * 5 + phase * 2) * 0.55 + math.sin(angle * 9 - phase) * 0.3
    return (
        _CENTER[0] + math.cos(angle) * (35 * swell + ripple),
        _CENTER[1] + math.sin(angle) * (44 * swell + ripple),
    )


def _rune(layer, center, angle, size, alpha, identity):
    shapes = (
        (((0, -1), (0, 1)), ((-0.6, -0.6), (0, -0.1), (0.6, -0.6))),
        (((-0.5, -1), (-0.5, 1)), ((0.5, -0.8), (-0.5, -0.2), (0.5, 0.4))),
        (((0, -1), (0, 1)), ((-0.6, 0.2), (0, 0.7), (0.6, 0.2))),
        (((-0.5, 1), (-0.5, -0.8), (0.5, -0.2), (-0.5, 0.3)),),
        (((-0.5, -0.8), (0.5, -0.2), (-0.5, 0.4), (0.5, 1)),),
        (((-0.5, -1), (0.5, -0.4), (-0.5, 0.2)), ((0, 0), (0, 1))),
    )
    cosine, sine = math.cos(angle), math.sin(angle)
    for stroke in shapes[identity % len(shapes)]:
        points = [
            (round(center[0] + (x * cosine - y * sine) * size),
             round(center[1] + (x * sine + y * cosine) * size))
            for x, y in stroke
        ]
        pygame.draw.lines(layer, (*_WARD[0], alpha), False, points, 3)
        pygame.draw.aalines(layer, (*_RUNE, alpha), False, points)


@lru_cache(maxsize=144)
def _ward_layer(frame, hits, foreground):
    layer = pygame.Surface(_SIZE, pygame.SRCALPHA)
    phase = frame * math.tau / 48
    strength = 0.45 + min(6, hits) / 6 * 0.55
    start = 0 if foreground else math.pi
    contour = [_point(index * math.tau / 96, phase) for index in range(96)]
    if not foreground:
        polygon(layer, contour, (*_WARD[0], 26))
        for index in range(18):
            angle = index * math.tau / 18
            point = _point(angle, phase, 0.92)
            mist(layer, point, 12, _WARD[0], 0.6 * strength)
        for index in range(6):
            theta = index * math.tau / 6 + 0.24
            point = (64 + math.cos(theta) * 26, 111 + math.sin(theta) * 7)
            if index < hits:
                _rune(layer, point, 0, 2.7, 130, index)
        crescent(layer, (64, 111), 30, math.sin(phase) * 0.18, 5.5, 2.4, 0.45, _WARD, flatten=0.28)
    for index in range(9):
        angle = start + (index + 0.5) * math.pi / 9
        opacity = (0.36 + 0.18 * math.sin(phase + index * 1.3)) * strength
        point = _point(angle, phase)
        mist(layer, point, 10, _WARD[1], opacity)
        points = [_point(angle - 0.17 + step * 0.034, phase) for step in range(11)]
        pygame.draw.lines(layer, (*_WARD[1], round(opacity * 90)), False,
                          [(round(x), round(y)) for x, y in points], 3)
        pygame.draw.aalines(layer, (*_WARD[2], round(opacity * 200)), False, points)
    for side in (-1, 1):
        for index in range(3):
            travel = (frame / 48 + index / 3 + (side + 1) * 0.13) % 1
            fade = math.sin(travel * math.pi) * strength
            x = 64 + side * (29 + math.sin(travel * 5 + phase) * 2)
            y = 112 - travel * 75
            if foreground:
                mist(layer, (x, y), 7, _WARD[1], fade * 0.35)
                spark(layer, (x, y), (side * 0.12, -0.8), _WARD[2], fade * 0.35, 2)
            elif index == 1:
                mist(layer, (x, y), 16, _WARD[0], fade * 0.8)
    for index in range(3):
        angle = start + (index + 0.5) * math.pi / 3
        point = _point(angle, phase, 0.99)
        _rune(layer, point, math.cos(angle) * 0.2, 3.0,
              round((125 + math.sin(phase + index * 2) * 35) * strength), index + (3 if foreground else 0))
    return layer


def _blit_ward(surface, layer, bounds):
    if bounds.width <= 0 or bounds.height <= 0:
        return
    width = max(30, bounds.width + 14)
    height = bounds.height + 8
    scale_x, scale_y = width / 70, height / 88
    fitted = pygame.transform.smoothscale(layer, (
        max(1, round(_SIZE[0] * scale_x)), max(1, round(_SIZE[1] * scale_y)),
    ))
    surface.blit(fitted, (
        round(bounds.centerx - width / 2 - 29 * scale_x),
        round(bounds.top - 4 - 29 * scale_y),
    ))


def draw_protection_ward(surface, bounds, hits, current_time, *, foreground=False):
    if hits <= 0 or bounds.width <= 0 or bounds.height <= 0:
        return
    layer = _ward_layer(current_time // 65 % 48, min(6, hits), foreground)
    _blit_ward(surface, layer, bounds)


def draw_protection_burst(surface, bounds, progress, broken=False):
    layer = pygame.Surface(_SIZE, pygame.SRCALPHA)
    fade = (1 - progress) ** 1.4
    phase = progress * math.tau
    swell = 1 + progress * (0.24 if broken else 0.07)
    for index in range(8):
        angle = index * math.tau / 8 + 0.23
        point = _point(angle, phase, swell)
        mist(layer, point, 16, _WARD[1], fade * 0.85)
        points = [_point(angle + step * 0.035, phase, swell) for step in range(12)]
        pygame.draw.lines(layer, (*_WARD[1], round(130 * fade)), False,
                          [(round(x), round(y)) for x, y in points], 4)
        pygame.draw.aalines(layer, (*_WARD[2], round(235 * fade)), False, points)
        _rune(layer, point, 0, 3.6, round(220 * fade), index)
    for index in range(15):
        angle = index * 2.399
        point = _point(angle, phase, 0.78 + progress * 0.48)
        point = (point[0], point[1] - math.sin(progress * math.pi) * (8 + index % 4 * 3))
        mist(layer, point, 8 + index % 3 * 2, _WARD[0], fade * 0.8)
        if index % 2:
            spark(layer, point, (math.cos(angle) * 0.6, -0.5), _WARD[2], fade * 0.6, 3)
    _blit_ward(surface, layer, bounds)
