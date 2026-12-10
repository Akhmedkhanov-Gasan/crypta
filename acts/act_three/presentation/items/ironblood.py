from functools import lru_cache
import math

import pygame


_SIZE = (112, 128)


@lru_cache(maxsize=192)
def _layer(frame, hits, burst, broken):
    layer = pygame.Surface(_SIZE, pygame.SRCALPHA)
    phase = frame * math.tau / 48
    fade = (1 - burst) ** 1.3
    strength = 0.75 + min(2, hits) * 0.125
    pulse = 0.84 + math.sin(phase) * 0.10
    spread = burst * 16 if broken else 0
    for side in (-1, 1):
        for strand in range(3):
            points = []
            for step in range(25):
                travel = step / 24
                y = 108 - travel * (73 - strand * 7)
                bow = math.sin(travel * math.pi)
                x = 56 + side * (18 + bow * (18 + strand * 3) + spread)
                x += math.sin(travel * 15 + phase + strand * 2) * (1.5 + bow)
                points.append((round(x), round(y)))
            alpha = round((135 - strand * 23) * fade * strength * pulse)
            pygame.draw.lines(layer, (29, 12, 15, alpha), False, points, 7)
            pygame.draw.lines(layer, (113, 28, 33, alpha), False, points, 3)
            pygame.draw.aalines(layer, (192, 99, 81, round(alpha * 0.85)), False, points[5:19])
            for branch in (8, 15):
                x, y = points[branch]
                twig = ((x, y), (x - side * 5, y - 4), (x - side * 7, y - 11))
                pygame.draw.lines(layer, (105, 39, 40, alpha), False, twig, 2)
        for index in range(4):
            travel = (frame / 48 + index / 4 + (side + 1) * 0.11) % 1
            x = round(56 + side * (28 + math.sin(travel * 8 + index) * 5 + spread))
            y = round(106 - travel * 65)
            alpha = round(math.sin(travel * math.pi) * 175 * fade)
            pygame.draw.line(layer, (190, 83, 62, alpha), (x, y), (x, y + 2), 1)
    for index in range(hits):
        x = 49 + index * 13
        pygame.draw.line(layer, (61, 19, 25, round(180 * fade)), (x - 3, 113), (x, 108), 3)
        pygame.draw.line(layer, (207, 132, 97, round(190 * fade)), (x, 108), (x + 3, 113), 2)
    if burst > 0:
        for index in range(12):
            angle = index * math.tau / 12 + 0.3
            radius = 23 + burst * 25
            x = 56 + math.cos(angle) * radius
            y = 72 + math.sin(angle) * radius * 0.8
            end = (round(x + math.cos(angle) * (5 + burst * 8)), round(y + math.sin(angle) * 6))
            pygame.draw.line(layer, (199, 105, 78, round(210 * fade)), (round(x), round(y)), end, 2)
    return layer


def draw_ironblood_guard(surface, bounds, current_time, hits):
    rectangle = pygame.Rect(bounds).inflate(14, 6)
    frame = current_time // 90 % 48
    layer = _layer(frame, min(2, int(hits)), 0, False)
    surface.blit(pygame.transform.smoothscale(layer, rectangle.size), rectangle)


def draw_ironblood_burst(surface, bounds, progress, *, broken=False):
    progress = max(0, min(1, progress))
    frame = min(47, round(progress * 47))
    layer = _layer(frame, 0 if broken else 2, round(progress * 24) / 24, broken)
    rectangle = pygame.Rect(bounds).inflate(22, 12)
    surface.blit(pygame.transform.smoothscale(layer, rectangle.size), rectangle)
