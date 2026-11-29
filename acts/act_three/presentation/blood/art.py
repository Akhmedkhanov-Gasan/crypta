from functools import lru_cache
import math
import random

import pygame


FLOOR_VARIANTS = 8
SPRAY_VARIANTS = 8
POOL_VARIANTS = 4
_SCALE = 3
_FLOOR_SHAPES = (
    ((-0.08, 0.02, 0.17, 0.09), (0.12, -0.02, 0.08, 0.05)),
    ((-0.12, -0.04, 0.09, 0.06), (0.02, 0.03, 0.12, 0.08), (0.16, 0.08, 0.06, 0.04)),
    ((0.01, 0.00, 0.13, 0.12), (-0.14, 0.06, 0.07, 0.04)),
    ((-0.03, -0.01, 0.22, 0.055), (0.15, 0.04, 0.06, 0.04)),
    ((-0.09, -0.07, 0.11, 0.06), (0.09, 0.04, 0.09, 0.065)),
    ((-0.12, 0.00, 0.075, 0.10), (0.01, 0.04, 0.08, 0.06), (0.12, -0.05, 0.055, 0.04)),
    ((0.00, 0.00, 0.19, 0.10), (0.15, -0.08, 0.05, 0.035)),
    ((-0.04, 0.02, 0.11, 0.08), (0.10, -0.05, 0.095, 0.05), (-0.17, -0.07, 0.045, 0.035)),
)
_POOL_SHAPES = (
    ((-0.05, 0.00, 0.31, 0.15), (0.19, 0.04, 0.16, 0.11)),
    ((-0.14, -0.01, 0.23, 0.14), (0.13, 0.03, 0.26, 0.105)),
    ((0.01, 0.00, 0.29, 0.19), (-0.23, 0.08, 0.12, 0.07)),
    ((-0.09, 0.04, 0.29, 0.12), (0.12, -0.07, 0.18, 0.13), (0.27, 0.07, 0.09, 0.05)),
)
_SPRAYS = (
    (10, 0.28, 1.35, 0.55, 0.026),
    (13, 0.72, 0.92, 0.62, 0.021),
    (9, 0.40, 1.12, 0.90, 0.032),
    (12, 0.95, 0.70, 0.42, 0.025),
    (8, 0.20, 1.65, 0.45, 0.024),
    (14, 0.58, 0.88, 0.72, 0.018),
    (10, 0.80, 1.05, 0.52, 0.030),
    (11, 0.38, 1.24, 0.76, 0.023),
)


def _blob(surface, center, radii, seed, color):
    rng = random.Random(seed)
    controls = []
    for index in range(12):
        angle = index * math.tau / 12
        irregularity = rng.uniform(0.82, 1.15)
        controls.append(pygame.Vector2(
            center[0] + math.cos(angle) * radii[0] * irregularity,
            center[1] + math.sin(angle) * radii[1] * irregularity,
        ))
    points = []
    for index in range(12):
        a, b, c, d = (controls[(index + offset) % 12] for offset in (-1, 0, 1, 2))
        for step in range(6):
            t = step / 6
            point = (b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t ** 2
                     + (-a + b * 3 - c * 3 + d) * t ** 3) * 0.5
            points.append((round(point.x * _SCALE), round(point.y * _SCALE)))
    pygame.draw.polygon(surface, color, points)


@lru_cache(maxsize=512)
def ground_texture(kind, variant, size, rotation=0):
    pool = kind == "pool"
    variant %= POOL_VARIANTS if pool else FLOOR_VARIANTS
    rng = random.Random(8719 + variant * 379 + pool * 4783)
    surface = pygame.Surface((size * _SCALE, size * _SCALE), pygame.SRCALPHA)
    shapes = (_POOL_SHAPES if pool else _FLOOR_SHAPES)[variant]
    for index, (x, y, width, height) in enumerate(shapes):
        center = (size * (0.5 + x), size * (0.5 + y))
        seed = variant * 173 + index * 31 + pool * 1703
        for scale, color in (
            (1.06, (26, 8, 12, 135)),
            (1.0, (60, 12, 19, 205)),
            (0.83, (48, 8, 15, 225) if pool else (73, 16, 23, 205)),
        ):
            _blob(surface, center, (size * width * scale, size * height * scale), seed, color)
        for grain in range(12 if pool else 7):
            offset = (rng.uniform(-width, width) * size * 0.65, rng.uniform(-height, height) * size * 0.65)
            point = (round((center[0] + offset[0]) * _SCALE), round((center[1] + offset[1]) * _SCALE))
            pygame.draw.circle(surface, (34, 9, 14, rng.randrange(35, 85)), point, rng.randrange(1, 4))
        if index == 0:
            _blob(surface, (center[0] - size * width * 0.2, center[1] - size * height * 0.26),
                  (size * width * 0.42, size * height * 0.055), seed + 173, (108, 36, 40, 64))
    for index in range(8 if pool else 15):
        angle = rng.uniform(0, math.tau)
        spread = rng.uniform(0.19, 0.41)
        center = (size * (0.5 + math.cos(angle) * spread), size * (0.5 + math.sin(angle) * spread * 0.55))
        radius = size * rng.uniform(0.008, 0.024)
        _blob(surface, center, (radius, radius * rng.uniform(0.45, 0.8)), index + variant * 67,
              (66, 12, 20, rng.randrange(125, 210)))
    texture = pygame.transform.smoothscale(surface, (size, size))
    if rotation:
        rotated = pygame.transform.rotozoom(texture, rotation * 15, 1)
        texture = pygame.Surface((size, size), pygame.SRCALPHA)
        texture.blit(rotated, rotated.get_rect(center=(size // 2, size // 2)))
    return texture


@lru_cache(maxsize=SPRAY_VARIANTS)
def spray_particles(variant):
    variant %= SPRAY_VARIANTS
    count, spread, speed, lift, radius = _SPRAYS[variant]
    rng = random.Random(1399 + variant * 1877)
    return tuple((
        rng.uniform(0.35, 1.0) * speed,
        rng.uniform(-spread, spread),
        rng.uniform(0.45, 1.15) * lift,
        radius * rng.uniform(0.45, 1.0),
        rng.uniform(0, 0.045),
    ) for _ in range(count))


def draw_spray(surface, center, direction, variant, elapsed, scale, tile_size):
    if not 0 <= elapsed < 620:
        return
    size = round(tile_size * 2.8 * scale)
    layer = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
    origin = pygame.Vector2(size, size)
    forward = pygame.Vector2(direction)
    if not forward.length_squared():
        forward = pygame.Vector2(1, 0)
    forward = forward.normalize()
    side = pygame.Vector2(-forward.y, forward.x)
    units = tile_size * scale * 2
    for index, (speed, spread, lift, radius, delay) in enumerate(spray_particles(variant)):
        time = elapsed / 1000 - delay
        if time <= 0:
            continue
        fade = max(0, 1 - time / 0.56) ** 0.65
        velocity = forward * speed + side * spread
        motion = pygame.Vector2(velocity.x * time * 0.72, velocity.y * time * 0.55 - lift * time + 1.8 * time ** 2)
        point = origin + motion * units
        previous = point - pygame.Vector2(velocity.x * 0.025, velocity.y * 0.018 - lift * 0.022 + 0.08 * time) * units
        thickness = max(0.65, radius * units * (1 - time * 0.7))
        tangent = point - previous
        if not tangent.length_squared():
            continue
        normal = pygame.Vector2(-tangent.y, tangent.x).normalize() * thickness
        points = [previous, point + normal, point + tangent * 0.25, point - normal]
        pygame.draw.polygon(layer, (30, 5, 11, round(190 * fade)), points)
        pygame.draw.circle(layer, (85 + index % 3 * 7, 13, 23, round(220 * fade)),
                           (round(point.x), round(point.y)), max(1, round(thickness * 0.65)))
    sprite = pygame.transform.smoothscale(layer, (size, size))
    surface.blit(sprite, sprite.get_rect(center=(round(center[0]), round(center[1]))))
