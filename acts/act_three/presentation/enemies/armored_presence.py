from functools import lru_cache
import math

import pygame

from acts.act_three.presentation.enemies.telegraph_art import _crescent, _disc, _ribbon


PRESENCE_COLORS = {
    "goblin": ((116, 24, 39), (207, 77, 83)),
    "archer": ((25, 65, 47), (91, 139, 96)),
    "brute": ((79, 34, 27), (164, 73, 45)),
    "sentinel": ((51, 62, 74), (155, 174, 180)),
    "priest": ((62, 95, 70), (175, 201, 153)),
}


def _wisp(surface, points, dark, light, width, opacity):
    _ribbon(surface, points, (*dark, round(opacity * 0.24)), width * 3.5)
    _ribbon(surface, points, (*dark, round(opacity * 0.70)), width * 1.7)
    _ribbon(surface, points, (*light, opacity), width * 0.45)


def _mote(surface, point, color, radius, opacity):
    _disc(surface, (*color, round(opacity * 0.09)), point, radius * 3)
    _disc(surface, (*color, round(opacity * 0.22)), point, radius * 1.8)
    _disc(surface, (*color, opacity), point, radius * 0.65)


def _goblin(surface, size, phase, front, dark, light):
    center = size * 0.82, size * 0.86
    for index in range(4):
        angle = phase + index * math.tau / 4
        if (math.sin(angle) > 0) != front:
            continue
        curl = math.sin(phase * 2 + index) * 0.06
        x = center[0] + math.cos(angle) * size * 0.40
        y = center[1] + math.sin(angle) * size * 0.16
        side = 1 if math.cos(angle) > 0 else -1
        points = ((x - side * size * 0.09, y + size * 0.15),
                  (x + side * size * 0.30, y - size * 0.03),
                  (x - side * size * 0.19, y - size * (0.31 + curl)),
                  (x + side * size * 0.02, y - size * 0.37))
        _wisp(surface, points, dark, light, size * 0.035, 115 if front else 170)
        _mote(surface, (x, y - size * 0.24), light, size * 0.018, 130)


def _archer(surface, size, phase, front, dark, light):
    for index in range(5):
        angle = -phase + index * math.tau / 5
        if (math.sin(angle) > 0) != front:
            continue
        x = size * (0.82 + math.cos(angle) * 0.40)
        y = size * (0.77 + math.sin(angle) * 0.20)
        drift = math.sin(phase + index * 1.3) * size * 0.08
        side = 1 if math.cos(angle) > 0 else -1
        points = ((x - side * size * 0.18, y + size * 0.14),
                  (x + side * size * 0.22, y + size * 0.12),
                  (x + side * size * 0.12, y - size * 0.25 + drift),
                  (x - side * size * 0.08, y - size * 0.30 + drift))
        _wisp(surface, points, dark, light, size * 0.026, 85 if front else 155)
        for turn in (-1, 1):
            _crescent(surface, (x, y - size * 0.08), size * 0.065,
                      angle + turn * 0.7, turn * 1.9, (*light, 120), size * 0.019, 0.55)


def _brute(surface, size, phase, front, dark, light):
    center = size * 0.82, size * 0.96
    for index in range(5):
        angle = phase + index * math.tau / 5
        if (math.sin(angle) > 0) != front:
            continue
        breath = 0.5 + math.sin(phase * 2 + index) * 0.5
        x = center[0] + math.cos(angle) * size * 0.43
        y = center[1] + math.sin(angle) * size * 0.13
        side = 1 if math.cos(angle) > 0 else -1
        points = ((x - side * size * 0.19, y + size * 0.05),
                  (x + side * size * 0.31, y + size * 0.15),
                  (x + side * size * 0.18, y - size * 0.14),
                  (x - side * size * 0.07, y - size * (0.18 + breath * 0.08)))
        _wisp(surface, points, dark, light, size * 0.065, 65 if front else 135)
        _mote(surface, (x, y - size * (0.08 + breath * 0.12)), light,
              size * (0.013 + breath * 0.006), round(80 + breath * 75))
    for index in range(3):
        rise = (phase / math.tau + index / 3) % 1
        if (index % 2 == 0) != front:
            continue
        point = (center[0] + math.sin(index * 2.7 + phase) * size * 0.33,
                 center[1] - size * rise * 0.54)
        _mote(surface, point, light, size * 0.012, round(math.sin(rise * math.pi) * 130))


def _sentinel(surface, size, phase, front, dark, light):
    for index in range(3):
        start = phase * (1 if index % 2 == 0 else -1) + index * 2.1
        for segment in range(4):
            angle = start + segment * 0.29
            if (math.sin(angle) > 0) != front:
                continue
            radius = size * (0.34 + index * 0.045)
            center = size * 0.82, size * (0.72 + index * 0.08)
            opacity = 95 if front else 170
            _crescent(surface, center, radius, angle, 0.48,
                      (*dark, round(opacity * 0.40)), size * 0.055, 0.64)
            _crescent(surface, center, radius, angle + 0.035, 0.40,
                      (*light, opacity), size * 0.015, 0.64)
    if not front:
        for side in (-1, 1):
            points = ((size * (0.82 + side * 0.34), size * 0.91),
                      (size * (0.82 + side * 0.57), size * 0.67),
                      (size * (0.82 + side * 0.28), size * 0.24),
                      (size * 0.82, size * 0.24))
            _wisp(surface, points, dark, light, size * 0.021, 100)


def _priest(surface, size, phase, front, dark, light):
    for index in range(3):
        angle = phase + index * math.tau / 3
        if (math.sin(angle) > 0) != front:
            continue
        x = size * (0.82 + math.cos(angle) * 0.35)
        y = size * (0.51 + math.sin(angle) * 0.20)
        sway = math.sin(phase + index * 2) * size * 0.04
        for side in (-1, 1):
            points = ((x, y + size * 0.16),
                      (x + side * size * 0.16, y + size * 0.05),
                      (x + side * size * 0.13 + sway, y - size * 0.13),
                      (x + sway, y - size * 0.22))
            _wisp(surface, points, dark, light, size * 0.022, 80 if front else 145)
        _mote(surface, (x + sway * 0.5, y - size * 0.04), light, size * 0.017, 140)
    for index in range(4):
        progress = (phase / math.tau + index / 4) % 1
        if (index % 2 == 0) != front:
            continue
        point = (size * (0.82 + math.sin(progress * math.tau + index) * 0.31),
                 size * (1.02 - progress * 0.81))
        _mote(surface, point, light, size * 0.011, round(math.sin(progress * math.pi) * 100))


_DRAWERS = {"goblin": _goblin, "archer": _archer, "brute": _brute,
            "sentinel": _sentinel, "priest": _priest}
_FRAME_DURATIONS = {"goblin": 90, "archer": 140, "brute": 170, "sentinel": 160, "priest": 160}


@lru_cache(maxsize=480)
def _presence(size, enemy_type, frame, front):
    extent = round(size * 1.64)
    surface = pygame.Surface((extent * 3, extent * 3), pygame.SRCALPHA)
    dark, light = PRESENCE_COLORS[enemy_type]
    _DRAWERS[enemy_type](surface, size, frame * math.tau / 48, front, dark, light)
    return pygame.transform.smoothscale(surface, (extent, extent))


def draw_armored_presence(surface, enemy, position, size, current_time, *, foreground=False):
    if not enemy.is_armored or enemy.health <= 0 or enemy.type not in _DRAWERS:
        return
    seed = sum((index + 1) * ord(character) for index, character in enumerate(enemy.name))
    frame_duration = _FRAME_DURATIONS[enemy.type]
    frame = (current_time // frame_duration + seed) % 48
    weight = round(255 * (current_time % frame_duration) / frame_duration)
    art = _presence(size, enemy.type, frame, foreground).copy()
    art.fill((255 - weight,) * 4, special_flags=pygame.BLEND_RGBA_MULT)
    following = _presence(size, enemy.type, (frame + 1) % 48, foreground).copy()
    following.fill((weight,) * 4, special_flags=pygame.BLEND_RGBA_MULT)
    art.blit(following, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
    surface.blit(art, (round(position[0] - size * 0.32), round(position[1] - size * 0.30)))
