from functools import lru_cache
import math

import pygame


_PLATES = (
    ((13, 20), (23, 15), (29, 24), (25, 37), (15, 34), (10, 26)),
    ((41, 15), (51, 20), (54, 26), (49, 34), (39, 37), (35, 24)),
    ((14, 39), (23, 35), (29, 42), (25, 53), (15, 50), (11, 44)),
    ((41, 35), (50, 39), (53, 44), (49, 50), (39, 53), (35, 42)),
    ((19, 53), (28, 51), (30, 59), (26, 65), (17, 63), (15, 58)),
    ((36, 51), (45, 53), (49, 58), (47, 63), (38, 65), (34, 59)),
)


@lru_cache(maxsize=6)
def _armor(hits):
    layer = pygame.Surface((64, 80), pygame.SRCALPHA)
    for index, points in enumerate(_PLATES[:hits]):
        pygame.draw.polygon(layer, (16, 15, 17, 235), points)
        inner = [(round(32 + (x - 32) * 0.90), y) for x, y in points]
        pygame.draw.polygon(layer, (68 + index % 2 * 9, 65 + index % 2 * 7, 59 + index % 2 * 5, 235), inner)
        pygame.draw.lines(layer, (145, 134, 111, 235), False, inner[:3], 2)
        pygame.draw.lines(layer, (29, 26, 26, 245), False, inner[2:] + inner[:1], 2)
        middle = (sum(x for x, y in points) // len(points), sum(y for x, y in points) // len(points))
        fracture = [points[0], middle, (middle[0] - 2, middle[1] + 4), points[3]]
        pygame.draw.lines(layer, (19, 17, 19, 245), False, fracture, 3)
        pygame.draw.lines(layer, (114, 83, 58, 200), False, fracture, 1)
    return layer


def stoneflesh_sprite(sprite, hits):
    if hits <= 0:
        return sprite
    result = sprite.copy()
    result.fill((169, 158, 143, 255), special_flags=pygame.BLEND_RGB_MULT)
    width, height = result.get_size()
    fractures = pygame.Surface((width, height), pygame.SRCALPHA)
    for index in range(5):
        x = width // 4 + index * max(1, width // 9)
        y = max(0, height - 62 + index % 3 * 9)
        points = [(x, y), (x - 3, y + 9), (x + 2, y + 15), (x - 2, y + 24)]
        pygame.draw.lines(fractures, (22, 21, 22, 135), False, points, 2)
        pygame.draw.lines(fractures, (170, 151, 119, 110), False, [(px + 1, py) for px, py in points], 1)
    silhouette = pygame.mask.from_surface(sprite).to_surface(
        setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0),
    )
    fractures.blit(silhouette, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    result.blit(fractures, (0, 0))
    return result


def draw_stoneflesh_armor(surface, position, hits, current_time):
    if hits <= 0:
        return
    surface.blit(_armor(min(6, hits)), (position[0], position[1] - 10))
    dust = pygame.Surface((80, 80), pygame.SRCALPHA)
    for index in range(5):
        progress = ((current_time + index * 431) % 2400) / 2400
        x = 14 + index * 13
        y = round(50 + progress * 19)
        pygame.draw.rect(dust, (135, 121, 99, round(85 * (1 - progress))), (x, y, 2, 2))
    surface.blit(dust, (position[0] - 8, position[1] - 5))


def draw_stoneflesh_burst(surface, position, progress, broken=False):
    layer = pygame.Surface((128, 128), pygame.SRCALPHA)
    alpha = round(230 * (1 - progress) ** 0.6)
    radius = round(18 + progress * (39 if broken else 26))
    for index in range(12):
        angle = index * math.tau / 12 + 0.17
        distance = radius * (0.7 + index % 3 * 0.15)
        x = round(64 + math.cos(angle) * distance)
        y = round(75 + math.sin(angle) * distance * 0.4 - math.sin(progress * math.pi) * (17 if broken else 28))
        size = 3 + index % 3
        shard = [(x - size, y - size), (x + size - 1, y - size - 2),
                 (x + size + 1, y + 1), (x, y + size), (x - size, y + 1)]
        pygame.draw.polygon(layer, (54, 49, 45, alpha), shard)
        pygame.draw.lines(layer, (176, 151, 110, alpha), False, shard[:3], 1)
        pygame.draw.circle(layer, (103, 93, 80, alpha // 5), (x, y + 7), size + 4)
    if not broken:
        for index in range(8):
            angle = index * math.tau / 8
            points = []
            for step in range(4):
                distance = 9 + step * radius / 3
                offset = math.sin(index * 7 + step * 5) * 3
                points.append((round(64 + math.cos(angle) * distance + offset),
                               round(82 + math.sin(angle) * distance * 0.36)))
            pygame.draw.lines(layer, (19, 14, 15, alpha), False, points, 3)
            pygame.draw.lines(layer, (141, 112, 77, alpha // 2), False, points, 1)
    surface.blit(layer, (position[0] - 32, position[1] - 48))
