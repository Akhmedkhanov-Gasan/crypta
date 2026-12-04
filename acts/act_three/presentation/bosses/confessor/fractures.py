import math
import random
from functools import lru_cache

import pygame

from acts.act_three.presentation.bosses.confessor.art import curve, dust, ribbon
from presentation.layout import ACT_THREE_TILE_SIZE


@lru_cache(maxsize=192)
def _texture(size, seed, warning):
    scale = 2
    span = size * scale
    surface = pygame.Surface((span * 2, span * 2), pygame.SRCALPHA)
    rng = random.Random(seed)
    angle = rng.uniform(-.7, .7)
    spine = []
    for index in range(19):
        t = index / 18
        x = (t - .5) * span * 1.05
        y = math.sin(t * math.pi * 2 + seed) * span * .07 + rng.uniform(-.025, .025) * span
        spine.append(pygame.Vector2(span + x * math.cos(angle) - y * math.sin(angle),
                                   span + x * math.sin(angle) * .6 + y * math.cos(angle)))
    if warning:
        for width, color in ((.10, (90, 44, 66, 45)), (.035, (144, 75, 101, 155)),
                             (.012, (193, 133, 143, 185))):
            ribbon(surface, spine, span * width, color)
    else:
        for width, color in ((.48, (10, 6, 15, 30)), (.37, (13, 8, 20, 70)),
                             (.27, (44, 29, 44, 240)), (.22, (98, 66, 80, 230)),
                             (.17, (23, 13, 31, 255)), (.125, (3, 2, 9, 255))):
            ribbon(surface, spine, span * width, color)
    for branch in range(6):
        start = spine[3 + branch * 2]
        side = -1 if branch % 2 else 1
        end = start + pygame.Vector2(rng.uniform(-.25, .25) * span, side * rng.uniform(.18, .38) * span)
        points = curve((start, start + pygame.Vector2(.09 * span, side * span * .05),
                        end + pygame.Vector2(-.10 * span, -side * span * .08), end))
        ribbon(surface, points, span * (.025 if warning else .075),
               (148, 80, 104, 150) if warning else (52, 29, 47, 215))
        if not warning:
            ribbon(surface, points, span * .034, (5, 3, 12, 245))
    if not warning:
        for index in range(24):
            point = spine[rng.randint(2, 16)]
            point = point + pygame.Vector2(rng.uniform(-.03, .03), rng.choice((-1, 1)) * rng.uniform(.08, .17)) * span
            radius = rng.uniform(.012, .04) * span
            color = rng.choice(((93, 82, 81, 220), (52, 46, 51, 230), (125, 102, 105, 190)))
            pygame.draw.polygon(surface, color, (point + (0, -radius), point + (radius, 0),
                                                 point + (radius * .35, radius * .55), point + (-radius, radius * .4)))
    return pygame.transform.smoothscale(surface, (size * 2, size * 2))


def draw_static_fractures(layer, encounter, size):
    for column, row in sorted(encounter["fractures"]):
        texture = _texture(size, column * 37 + row * 71, False)
        layer.blit(texture, (round((column - .5) * size), round((row - .45) * size)))


def draw_fractures(context, layer, encounter, now):
    size = ACT_THREE_TILE_SIZE
    opened = encounter.get("fracture_opened_at", -2000)
    opening = max(0, min(1, (now - opened) / 850))
    for cell in sorted(encounter["fractures"]):
        x = (cell[0] + .5) * size - context.camera_x
        y = (cell[1] + .55) * size - context.camera_y
        if not layer.get_rect().inflate(size * 2, size * 2).collidepoint(x, y):
            continue
        seed = cell[0] * 37 + cell[1] * 71
        if opening < 1:
            texture = _texture(size, seed, False)
            height = max(1, round(size * 2 * (.15 + .85 * opening)))
            texture = pygame.transform.smoothscale(texture, (size * 2, height))
            layer.blit(texture, (round(x - texture.get_width() / 2), round(y - texture.get_height() / 2)))
        if seed % 3 == 0:
            dust(layer, (x, y), size, now, seed, count=5, intensity=.65)
        if opening < 1:
            for index in range(10):
                angle = seed + index * 2.399
                flight = math.sin(opening * math.pi) * size
                px = x + math.cos(angle) * flight * .47
                py = y + math.sin(angle) * flight * .17 - flight * (.25 + index % 3 * .1)
                radius = 1 + index % 3
                pygame.draw.polygon(layer, (105, 86, 97, round(210 * (1 - opening))),
                                    ((px - radius, py), (px, py - radius * 2), (px + radius, py + radius)))
    pending = encounter["hazard_pending"]
    if encounter.get("fracture_release"):
        pending = {"kind": "fractures", "cells": encounter["fracture_release"]}
    if pending and pending["kind"] == "fractures":
        for cell in sorted(pending["cells"]):
            x = (cell[0] + .5) * size - context.camera_x
            y = (cell[1] + .55) * size - context.camera_y
            patch = _texture(size, cell[0] * 37 + cell[1] * 71, True)
            patch.set_alpha(round(175 + math.sin(now / 135) * 60))
            layer.blit(patch, (round(x - size), round(y - size)))
            dust(layer, (x, y), size * .65, now, cell[0] + cell[1], count=6, intensity=.7)
