from functools import lru_cache
import math

import pygame

from presentation.layout import ACT_THREE_TILE_SIZE


_PALETTES = {
    "fire_bomb": (164, 83, 48),
    "flash_bomb": (166, 153, 110),
    "blast_charge": (148, 107, 78),
    "spring_trap": (148, 125, 104),
    "scroll_of_binding": (140, 122, 157),
    "scroll_of_arcane_impulse": (179, 93, 51),
}


def telegraph_color(item_id, valid):
    return _PALETTES.get(item_id, (153, 133, 106)) if valid else (145, 49, 55)


def _sigil(layer, item_id, color, frame, size):
    mid = size // 2
    ink = (*color, round(175 + math.sin(frame * math.tau / 16) * 35))
    ring = pygame.Rect(mid - 14, mid - 14, 28, 28)
    for index in range(3):
        start = index * math.tau / 3 + 0.12
        pygame.draw.arc(layer, (*color, 110), ring, start, start + 1.5, 1)
    if item_id == "fire_bomb":
        flame = [(mid - 7, mid + 7), (mid - 9, mid), (mid - 3, mid - 6),
                 (mid - 2, mid), (mid + 4, mid - 11), (mid + 8, mid + 1), (mid + 4, mid + 8)]
        pygame.draw.lines(layer, ink, False, flame, 1)
        pygame.draw.line(layer, ink, (mid, mid + 7), (mid + 2, mid), 2)
    elif item_id == "flash_bomb":
        pygame.draw.circle(layer, ink, (mid, mid), 4, 1)
        for index in range(6):
            angle = index * math.tau / 6
            start = (round(mid + math.cos(angle) * 7), round(mid + math.sin(angle) * 7))
            end = (round(mid + math.cos(angle) * 11), round(mid + math.sin(angle) * 11))
            pygame.draw.line(layer, ink, start, end, 1)
    elif item_id == "blast_charge":
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            points = [(mid + dx * 12, mid + dy * 12), (mid + dx * 6 - dy * 2, mid + dy * 6 + dx * 2),
                      (mid + dx * 3 + dy * 2, mid + dy * 3 - dx * 2), (mid, mid)]
            pygame.draw.lines(layer, ink, False, points, 2)
    elif item_id == "spring_trap":
        pygame.draw.arc(layer, ink, ring.inflate(-7, -7), 0.2, math.pi - 0.2, 2)
        pygame.draw.arc(layer, ink, ring.inflate(-7, -7), math.pi + 0.2, math.tau - 0.2, 2)
        for offset in (-6, 0, 6):
            pygame.draw.line(layer, ink, (mid + offset, mid - 8), (mid + offset + 2, mid - 3), 1)
            pygame.draw.line(layer, ink, (mid + offset, mid + 8), (mid + offset - 2, mid + 3), 1)
    elif item_id == "scroll_of_arcane_impulse":
        pygame.draw.line(layer, ink, (mid, mid + 10), (mid, mid - 8), 2)
        pygame.draw.lines(layer, ink, False, ((mid - 5, mid - 3), (mid, mid - 10), (mid + 5, mid - 3)), 1)
        for side in (-1, 1):
            points = ((mid + side * 3, mid + 8), (mid + side * 7, mid + 2),
                      (mid + side * 4, mid - 2), (mid + side * 6, mid - 6))
            pygame.draw.lines(layer, ink, False, points, 1)
    elif item_id == "scroll_of_binding":
        for offset in (-6, 0, 6):
            pygame.draw.ellipse(layer, ink, (mid - 4 + offset, mid - 5 + offset, 8, 10), 1)
    else:
        rune = [(mid - 5, mid), (mid, mid - 9), (mid + 5, mid), (mid, mid + 9), (mid - 5, mid)]
        pygame.draw.lines(layer, ink, False, rune, 1)
        pygame.draw.line(layer, ink, (mid - 8, mid + 4), (mid + 8, mid - 4))


@lru_cache(maxsize=192)
def _marker(size, item_id, edges, seed, frame, valid, center):
    layer = pygame.Surface((size, size), pygame.SRCALPHA)
    color = telegraph_color(item_id, valid)
    pulse = (math.sin(frame * math.tau / 16) + 1) / 2
    perimeter = []
    borders = []
    for side in range(4):
        points = []
        for step in range(9):
            along = 2 + step * (size - 5) / 8
            inset = 3 + ((seed + step * 13 + side * 7) % 4)
            point = ((along, inset), (size - inset, along),
                     (size - along, size - inset), (inset, size - along))[side]
            points.append(tuple(round(value) for value in point))
        perimeter.extend(points)
        if edges & (1 << side):
            borders.append(points)
    pygame.draw.polygon(layer, (27, 12, 18, 66), perimeter)
    for index in range(7):
        x = 8 + (seed * 7 + index * 19) % (size - 16)
        y = 8 + (seed * 11 + index * 23) % (size - 16)
        pygame.draw.circle(layer, (11, 8, 12, 22), (x, y), 8 + index % 3 * 3)
        pygame.draw.line(layer, (*color, 70), (x, y), (x + 2, y - 2), 1)
    for points in borders:
        pygame.draw.lines(layer, (8, 6, 10, 220), False, points, 5)
        pygame.draw.lines(layer, (*color, round(155 + pulse * 45)), False, points, 1)
    if center:
        mid = size // 2
        radius = size // 4
        for index in range(4):
            angle = index * math.pi / 2 + math.pi / 4
            start = (round(mid + math.cos(angle) * radius), round(mid + math.sin(angle) * radius))
            end = (round(mid + math.cos(angle) * (radius + 7)), round(mid + math.sin(angle) * (radius + 7)))
            pygame.draw.line(layer, (10, 7, 10, 235), start, end, 4)
            pygame.draw.line(layer, (*color, 220), start, end, 2)
        _sigil(layer, item_id, color, frame, size)
    if not valid:
        pygame.draw.line(layer, (*color, 220), (18, 18), (size - 18, size - 18), 2)
        pygame.draw.line(layer, (*color, 220), (size - 18, 18), (18, size - 18), 2)
    return layer


def draw_consumable_telegraph(context, cells, target, item_id, valid, current_time):
    cells = set(cells).intersection(context.floor.visible_cells)
    size = ACT_THREE_TILE_SIZE
    for column, row in cells:
        neighbors = ((column, row - 1), (column + 1, row),
                     (column, row + 1), (column - 1, row))
        edges = sum(1 << index for index, cell in enumerate(neighbors) if cell not in cells)
        marker = _marker(size, item_id, edges, (column * 7 + row * 13) % 4,
                         current_time // 110 % 16, valid, (column, row) == target)
        context.view_surface.blit(marker, (column * size - context.camera_x, row * size - context.camera_y))
