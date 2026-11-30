from functools import lru_cache
import math

import pygame

from acts.act_three.presentation.berserker.effect_brushes import crescent, mist, spark


_IRON = (105, 111, 119)
_SPIRIT = (140, 119, 165)


@lru_cache(maxsize=144)
def _link(size, edge_on, angle_step):
    scale = 3
    length = max(6, size)
    breadth = 3.0 if edge_on else 6.0
    canvas = pygame.Surface((round((length + 9) * scale), round((breadth + 9) * scale)), pygame.SRCALPHA)
    rect = pygame.Rect(round(4 * scale), round(4 * scale), round(length * scale), round(breadth * scale))
    pygame.draw.ellipse(canvas, (7, 8, 12, 225), rect.inflate(3 * scale, 3 * scale), 2 * scale)
    pygame.draw.ellipse(canvas, (40, 41, 49, 255), rect, 2 * scale)
    pygame.draw.ellipse(canvas, (*_IRON, 250), rect.inflate(-scale, -scale), scale)
    pygame.draw.arc(canvas, (193, 187, 189, 245), rect, 0.2, 2.8, scale)
    pygame.draw.arc(canvas, (60, 48, 70, 235), rect, 3.4, 6.0, scale)
    if edge_on:
        pygame.draw.line(canvas, (161, 152, 164, 230),
                         (rect.left + 2 * scale, rect.centery), (rect.right - 2 * scale, rect.centery), scale)
    canvas = pygame.transform.smoothscale(canvas, (round(canvas.get_width() / scale), round(canvas.get_height() / scale)))
    return pygame.transform.rotozoom(canvas, angle_step * 5, 1)


def _curve(start, control, end):
    return [
        ((1 - t) ** 2 * start[0] + 2 * (1 - t) * t * control[0] + t ** 2 * end[0],
         (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * control[1] + t ** 2 * end[1])
        for t in (index / 24 for index in range(25))
    ]


def _chain(layer, points, link_size, opacity):
    spacing = link_size * 0.66
    remaining = 0.0
    link_index = 0
    for start, end in zip(points, points[1:]):
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length < 0.001:
            continue
        while remaining <= length:
            center = (round(start[0] + dx * remaining / length), round(start[1] + dy * remaining / length))
            angle = round(math.degrees(math.atan2(-dy, dx)) / 5) % 72
            link = _link(link_size, bool(link_index % 2), angle)
            if opacity < 255:
                link = link.copy()
                link.set_alpha(opacity)
            layer.blit(link, link.get_rect(center=center))
            remaining += spacing
            link_index += 1
        remaining -= length


def draw_binding_chains(surface, position, width, height, current_time, *, foreground=True):
    padding = 24
    layer = pygame.Surface((round(width + padding * 2), round(height + padding * 2)), pygame.SRCALPHA)
    cx = padding + width / 2
    cy = padding + height * 0.47
    phase = current_time / 650
    size = max(8, min(12, round(width * 0.14)))
    tension = math.sin(phase) * 0.55
    if not foreground:
        for side in (-1, 1):
            anchor = (cx + side * width * 0.43, padding + height * 0.91)
            mist(layer, anchor, max(8, width * 0.14), (29, 19, 37), 0.85)
            mist(layer, anchor, 7, _SPIRIT, 0.25)
            _chain(layer, _curve(anchor, (cx + side * width * 0.53, cy + height * 0.12),
                                  (cx - side * width * 0.25, cy - height * 0.13)), size, 160)
    for index, offset in enumerate((-0.08, 0.13)):
        start = 0 if foreground else math.pi
        points = []
        for step in range(33):
            angle = start + step * math.pi / 32
            points.append((cx + math.cos(angle) * width * 0.36,
                           cy + height * offset + math.sin(angle) * height * 0.12
                           + math.cos(angle) * (3 if index else -4) + tension))
        _chain(layer, points, size, 255 if foreground else 150)
    if foreground:
        for side in (-1, 1):
            anchor = (cx + side * width * 0.43, padding + height * 0.91)
            torso = (cx - side * width * 0.17, cy + height * 0.12)
            _chain(layer, _curve(torso, (cx + side * width * 0.13, cy + height * 0.29), anchor), size, 235)
            ring = _link(size + 2, False, 0)
            layer.blit(ring, ring.get_rect(center=(round(anchor[0]), round(anchor[1]))))
        for index in range(5):
            progress = (current_time / 1900 + index / 5) % 1
            side = -1 if index % 2 else 1
            point = (cx + side * width * (0.32 + progress * 0.08),
                     padding + height * (0.85 - progress * 0.46))
            fade = math.sin(progress * math.pi)
            mist(layer, point, 8, (35, 21, 46), fade * 0.65)
            if index % 2:
                spark(layer, point, (side * 0.1, -0.7), _SPIRIT, fade * 0.3, 2)
    surface.blit(layer, (round(position[0] - padding), round(position[1] - padding)))


def draw_binding_invocation(surface, position, progress):
    layer = pygame.Surface((128, 128), pygame.SRCALPHA)
    fade = (1 - progress) ** 1.3
    palette = ((20, 14, 28), (66, 48, 82), _SPIRIT)
    for index in range(8):
        angle = index * 2.399
        radius = 19 + progress * 13
        point = (64 + math.cos(angle) * radius,
                 96 + math.sin(angle) * radius * 0.27 - math.sin(progress * math.pi) * (5 + index % 3 * 3))
        mist(layer, point, 13, palette[0], fade * 0.9)
        mist(layer, point, 7, palette[1], fade * 0.65)
        if index % 2:
            spark(layer, point, (math.cos(angle) * 0.2, -0.6), _SPIRIT, fade * 0.45, 2)
    crescent(layer, (64, 96), 25, progress * 1.2, 4.8, 2.8, fade * 0.6, palette, flatten=0.28)
    surface.blit(layer, (round(position[0] - 32), round(position[1] - 40)))
