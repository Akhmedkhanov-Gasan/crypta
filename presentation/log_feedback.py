from time import monotonic

import pygame


def draw_new_log_entry(screen, message, rectangle):
    added_at = getattr(message, "added_at", None)
    if added_at is None or rectangle.width <= 0 or rectangle.height <= 0:
        return
    age = monotonic() - added_at
    if not 0 <= age < 1.2:
        return
    strength = (1.0 - age / 1.2) ** 2
    highlight = pygame.Surface(rectangle.size, pygame.SRCALPHA)
    highlight.fill((158, 128, 91, round(75 * strength)))
    pygame.draw.line(
        highlight,
        (207, 176, 133, round(175 * strength)),
        (0, 0),
        (0, rectangle.height - 1),
    )
    screen.blit(highlight, rectangle)
