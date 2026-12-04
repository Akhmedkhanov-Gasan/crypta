import math

import pygame

from acts.act_three.presentation.bosses.confessor.buffers import effect_surface
from presentation.layout import ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y


_TRAIL = {"enemy": None, "health": 0, "updated": 0}


def draw_health(screen, encounter, font, now):
    enemy = encounter["enemy"]
    width = min(470, ACT_THREE_VIEW_WIDTH - 100)
    left = ACT_THREE_VIEW_X + (ACT_THREE_VIEW_WIDTH - width) // 2
    top = ACT_THREE_VIEW_Y + 51
    height = 13
    if _TRAIL["enemy"] is not enemy or now < _TRAIL["updated"]:
        _TRAIL.update(enemy=enemy, health=enemy.health, updated=now)
    delta = min(100, max(0, now - _TRAIL["updated"]))
    _TRAIL["updated"] = now
    _TRAIL["health"] = max(enemy.health, _TRAIL["health"] - enemy.max_health * delta / 1400)
    health = max(0, min(1, enemy.health / max(1, enemy.max_health)))
    trail = max(health, min(1, _TRAIL["health"] / max(1, enemy.max_health)))
    panel = effect_surface("hud", (width + 76, 61))
    panel.fill((0, 0, 0, 0))
    x, y = 38, 33
    pygame.draw.polygon(panel, (8, 5, 13, 185),
                        ((7, 25), (30, 12), (width / 2 + 38, 0), (width + 46, 12),
                         (width + 69, 25), (width + 46, 54), (30, 54)))
    title = font.render("C O N F E S S O R", True, (224, 205, 207))
    panel.blit(title, title.get_rect(midbottom=(width // 2 + x, y - 6)))
    frame = ((x - 9, y + height / 2), (x - 2, y - 3), (x + width + 2, y - 3),
             (x + width + 9, y + height / 2), (x + width + 2, y + height + 3), (x - 2, y + height + 3))
    pygame.draw.polygon(panel, (13, 8, 18, 255), frame)
    pygame.draw.lines(panel, (115, 91, 105, 240), True, frame, 1)
    pygame.draw.rect(panel, (31, 17, 33), (x, y, width, height))
    pygame.draw.rect(panel, (119, 81, 99), (x, y, round(width * trail), height))
    filled = round(width * health)
    flash = max(0, 1 - (now - enemy.hit_animation_started_at) / 300)
    for row in range(height if filled > 0 else 0):
        light = math.sin(row / (height - 1) * math.pi)
        color = (round(91 + light * 61 + flash * 28), round(33 + light * 27 + flash * 17),
                 round(63 + light * 42 + flash * 20))
        pygame.draw.line(panel, color, (x, y + row), (x + max(0, filled - 1), y + row))
    if filled > 0:
        pygame.draw.line(panel, (216, 163, 178), (x + filled - 1, y + 2), (x + filled - 1, y + height - 3))
    pygame.draw.line(panel, (153, 115, 130), (x, y - 1), (x + width, y - 1))
    pygame.draw.line(panel, (53, 34, 48), (x, y + height), (x + width, y + height))
    for fraction in (.75, .65, .50, .20):
        mark = round(x + fraction * width)
        color = (151, 121, 137) if health > fraction else (65, 46, 62)
        pygame.draw.polygon(panel, color, ((mark - 2, y + height + 5), (mark, y + height + 2),
                                          (mark + 2, y + height + 5), (mark, y + height + 7)))
    for side in (-1, 1):
        anchor = x - 16 if side == -1 else x + width + 16
        center = y + height / 2
        pygame.draw.polygon(panel, (117, 91, 108), ((anchor, center - 8), (anchor + 5, center),
                                                  (anchor, center + 8), (anchor - 5, center)), 1)
        pygame.draw.polygon(panel, (145, 67, 96), ((anchor, center - 4), (anchor + 2, center),
                                                 (anchor, center + 4), (anchor - 2, center)))
        for link in range(3):
            cx = anchor + side * (7 + link * 4)
            pygame.draw.ellipse(panel, (90, 72, 88), (round(cx - 3), round(center - 2), 6, 4), 1)
    screen.blit(panel, (left - x, top - y))
    return left, top + height + 14, width
