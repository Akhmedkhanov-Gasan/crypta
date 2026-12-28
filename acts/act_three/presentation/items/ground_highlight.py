import math
from functools import lru_cache

import pygame
from acts.act_three.items.special import HEART_OF_THE_DEPTHS, PENITENT_KEY


RARE_DROPS = {
    PENITENT_KEY: ((232, 185, 92), (255, 241, 185)),
    HEART_OF_THE_DEPTHS: ((180, 42, 84), (246, 150, 163)),
}


@lru_cache(maxsize=128)
def _outline(sprite):
    mask = pygame.mask.from_surface(sprite, 32)
    width, height = sprite.get_size()
    outer = pygame.mask.Mask((width + 2, height + 2))
    for offset in ((0, 1), (2, 1), (1, 0), (1, 2)):
        outer.draw(mask, offset)
    outer.erase(mask, (1, 1))
    return outer.to_surface(setcolor=(202, 181, 134, 150), unsetcolor=(0, 0, 0, 0))


@lru_cache(maxsize=48)
def _rare_glow(size, color):
    glow = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
    for radius in range(size - 1, 0, -1):
        alpha = round(105 * (1 - radius / size) ** 2)
        pygame.draw.circle(glow, (*color, alpha), (size, size), radius)
    return glow


def _draw_rare_aura(screen, sprite, position, current_time, kind):
    color, bright = RARE_DROPS[kind]
    size = sprite.get_width()
    center = (position[0] + size // 2, position[1] + sprite.get_height() // 2)
    phase = current_time / 1050
    heartbeat = max(0.0, math.cos(phase * 2.6)) ** 9 if kind == HEART_OF_THE_DEPTHS else 0.0
    glow = _rare_glow(max(1, size // 2), color).copy()
    glow.set_alpha(round(165 + math.sin(phase) * 30 + heartbeat * 50))
    screen.blit(glow, glow.get_rect(center=center))
    aura = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
    radius = size * (0.21 + heartbeat * 0.12)
    pygame.draw.ellipse(
        aura, (*color, round(80 + heartbeat * 100)),
        (size - radius, size + size * 0.12 - radius * 0.27, radius * 2, radius * 0.54), 1,
    )
    for index in range(7):
        age = (phase * 0.42 + index / 7) % 1
        angle = index * 2.4 + phase
        x = round(size + math.cos(angle) * (radius + age * size * 0.14))
        y = round(size + math.sin(angle) * size * 0.09 - age * size * 0.48)
        alpha = round(235 * math.sin(math.pi * age))
        if kind == PENITENT_KEY:
            pygame.draw.line(aura, (*bright, alpha), (x, y - 4), (x, y + 4))
            pygame.draw.line(aura, (*color, alpha), (x - 2, y), (x + 2, y))
        else:
            pygame.draw.circle(aura, (*color, alpha // 2), (x, y), 4)
            pygame.draw.circle(aura, (*bright, alpha), (x, y), 2)
    screen.blit(aura, aura.get_rect(center=center))


def draw_ground_sprite(screen, sprite, position, current_time, kind=None):
    if kind in RARE_DROPS:
        _draw_rare_aura(screen, sprite, position, current_time, kind)
    outline = _outline(sprite).copy()
    outline.set_alpha(round(100 + 25 * math.sin(current_time / 650)))
    screen.blit(outline, (position[0] - 1, position[1] - 1))
    screen.blit(sprite, position)
