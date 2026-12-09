import pygame


def draw_belt_slot_highlight(screen, rectangle, *, scale=1.0, focused=False):
    inset = max(1, round(2 * scale))
    target = rectangle.inflate(-2 * inset, -2 * inset)
    if min(target.size) < 8:
        return
    layer = pygame.Surface(target.size, pygame.SRCALPHA)
    stroke = max(1, round(scale))
    margin = stroke
    left, top = margin, margin
    right, bottom = target.width - margin - 1, target.height - margin - 1
    cut = min(max(3, round(6 * scale)), (right - left) // 4, (bottom - top) // 4)
    contour = (
        (left + cut, top), (right - cut, top),
        (right, top + cut), (right, bottom - cut),
        (right - cut, bottom), (left + cut, bottom),
        (left, bottom - cut), (left, top + cut),
    )
    pygame.draw.polygon(layer, (160, 153, 143, 18 if focused else 8), contour)
    pygame.draw.lines(layer, (12, 11, 10, 225), True, contour, stroke * 3)
    pygame.draw.lines(layer, (118, 111, 100, 165 if focused else 100), True, contour, stroke)
    reach = min(cut * 2, (right - left) // 3, (bottom - top) // 3)
    edge = (207, 196, 176, 230) if focused else (160, 151, 136, 160)
    for x, y, dx, dy in (
        (left, top, 1, 1),
        (right, top, -1, 1),
        (right, bottom, -1, -1),
        (left, bottom, 1, -1),
    ):
        pygame.draw.lines(layer, edge, False, (
            (x, y + dy * reach),
            (x, y + dy * cut),
            (x + dx * cut, y),
            (x + dx * reach, y),
        ), stroke)
    center = (left + right) // 2
    jewel = max(1, min(round(2 * scale), cut // 2))
    for y, direction in ((top, 1), (bottom, -1)):
        pygame.draw.polygon(layer, edge, (
            (center - jewel, y + direction * jewel),
            (center, y),
            (center + jewel, y + direction * jewel),
            (center, y + direction * jewel * 2),
        ))
    screen.blit(layer, target)


def draw_slot_highlight(screen, rectangle, *, scale=1.0, focused=False):
    if rectangle.width <= 0 or rectangle.height <= 0:
        return
    stroke = max(1, round(scale))
    inset = max(1, round(2 * scale))
    target = rectangle.inflate(-inset * 2, -inset * 2)
    if target.width <= 0 or target.height <= 0:
        return
    layer = pygame.Surface(target.size, pygame.SRCALPHA)
    bounds = layer.get_rect()
    radius = min(max(1, round(3 * scale)), min(bounds.size) // 2)
    pygame.draw.rect(layer, (180, 180, 180, 22 if focused else 12), bounds, border_radius=radius)
    pygame.draw.rect(layer, (123, 123, 123, 140 if focused else 85), bounds, width=stroke, border_radius=radius)
    length = min(max(2, round(7 * scale)), target.width // 3, target.height // 3)
    edge = (211, 211, 211, 235) if focused else (168, 168, 168, 180)
    for x, y, dx, dy in (
        (0, 0, 1, 1),
        (bounds.width - 1, 0, -1, 1),
        (0, bounds.height - 1, 1, -1),
        (bounds.width - 1, bounds.height - 1, -1, -1),
    ):
        pygame.draw.line(layer, edge, (x, y), (x + dx * length, y), stroke)
        pygame.draw.line(layer, edge, (x, y), (x, y + dy * length), stroke)
    screen.blit(layer, target)
