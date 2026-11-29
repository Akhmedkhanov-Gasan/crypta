import math

import pygame


def _chain(surface, points):
    for start, end in zip(points, points[1:]):
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length < 1:
            continue
        along = dx / length, dy / length
        normal = -along[1], along[0]
        count = max(1, round(length / 6))
        for index in range(count):
            progress = (index + 0.5) / count
            center = start[0] + dx * progress, start[1] + dy * progress
            half_width = 2.2 if index % 2 else 1.3
            vertices = [
                (
                    round(center[0] + along[0] * a + normal[0] * b),
                    round(center[1] + along[1] * a + normal[1] * b),
                )
                for a, b in ((-4, 0), (-2, -half_width), (2, -half_width),
                             (4, 0), (2, half_width), (-2, half_width))
            ]
            pygame.draw.polygon(surface, (25, 23, 26), vertices, width=3)
            pygame.draw.polygon(surface, (128, 117, 103), vertices, width=1)
            pygame.draw.line(surface, (206, 194, 165), vertices[1], vertices[2])


def draw_binding_chains(surface, position, width, height, current_time):
    left, top = position
    center_x = left + width / 2
    center_y = top + height * 0.53
    sway = math.sin(current_time / 230) * 0.7
    for offset in (-7, 5):
        points = [
            (
                center_x + math.cos(index * math.tau / 20) * width * 0.40,
                center_y + offset + math.sin(index * math.tau / 20) * height * 0.15 + sway,
            )
            for index in range(21)
        ]
        _chain(surface, points)
    for sign in (-1, 1):
        anchor = (left + width * (0.5 + sign * 0.43), top + height * 0.91)
        _chain(surface, (anchor, (center_x - sign * 9, center_y - 10)))
        pygame.draw.ellipse(surface, (73, 62, 54), (anchor[0] - 5, anchor[1] - 2, 10, 5), 2)
    lock = pygame.Rect(round(center_x - 5), round(center_y - 1), 10, 11)
    pygame.draw.rect(surface, (31, 26, 25), lock.inflate(2, 2), border_radius=2)
    pygame.draw.rect(surface, (143, 111, 69), lock, border_radius=2)
    pygame.draw.line(surface, (223, 191, 131), lock.topleft, lock.topright)
    pygame.draw.circle(surface, (35, 29, 27), lock.center, 2)
