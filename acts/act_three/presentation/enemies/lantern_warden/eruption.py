import math
from functools import lru_cache

import pygame
from .ground_effects import ground_warning

from acts.act_three.enemies.lantern_warden.settings import (
    warden_blast_charge_turns,
    warden_blast_turns_left,
    warden_is_charging,
)
from acts.act_three.presentation.enemies.lantern_warden.lantern_warden_effects import (
    WARDEN_FIREFLY_COLOR,
    WARDEN_FIREFLY_CORE_COLOR,
    _fog_puff,
    _unit,
)




def _draw_rifts(context, cells, size, now, origin, *, charge=None, elapsed=0):
    for x, y in cells:
        if (x, y) not in context.floor.visible_cells:
            continue
        seed = x * 73856093 ^ y * 19349663
        distance = math.hypot(x - origin[0], y - origin[1])
        frame = (now // 59 - round(distance * 2) + seed % 16) % 16
        pattern = ground_warning(size, seed % 8, frame, 2)
        center = (round((x + 0.5) * size - context.camera_x),
                  round((y + 0.5) * size - context.camera_y))
        if charge is None:
            age = elapsed - round(distance * 22 + _unit(seed, 4) * 32)
            if not 0 <= age < 660:
                continue
            progress = age / 660
            extent = round(size * (0.64 + 0.36 * progress))
            marker = pygame.transform.smoothscale(pattern, (extent, extent))
            marker.set_alpha(round(255 * (1 - progress) ** 1.4))
        else:
            phase = now * (0.005 + 0.003 * charge) - distance * 0.87 + _unit(seed, 2)
            pulse = (1 + math.sin(phase)) / 2
            extent = round(size * (0.86 + 0.14 * pulse))
            marker = pygame.transform.smoothscale(pattern, (extent, extent))
            marker.set_alpha(round(122 + charge * 87 + pulse * 43))
        context.view_surface.blit(marker, marker.get_rect(center=center))


def draw_eruption_warning(context, enemy, now, size):
    total = warden_blast_charge_turns(enemy)
    charge = (total - warden_blast_turns_left(enemy)) / max(1, total - 1)
    origin = (enemy.column + 0.5, enemy.row + 0.5)
    _draw_rifts(context, enemy.attack_targets, size, now, origin, charge=charge)
    for x, y in enemy.lantern_warden_blast_cover:
        if (x, y) not in context.floor.visible_cells:
            continue
        shadow = _fog_puff(max(4, round(size * 0.44)), (17, 29, 28))
        center = (round((x + 0.5) * size - context.camera_x),
                  round((y + 0.5) * size - context.camera_y))
        context.view_surface.blit(shadow, shadow.get_rect(center=center))


def draw_eruption_impact(context, enemy, now, size, elapsed):
    origin = (enemy.column + 0.5, enemy.row + 0.5)
    _draw_rifts(context, enemy.attack_effect_positions, size, now, origin, elapsed=elapsed)


@lru_cache(maxsize=12)
def _countdown_digit(turns, size):
    font = pygame.font.Font(None, size)
    return (
        font.render(str(turns), True, WARDEN_FIREFLY_CORE_COLOR),
        font.render(str(turns), True, (14, 15, 8)),
    )


def _draw_countdown(surface, position, size, now, turns, total):
    radius = max(13, round(size * 0.14))
    center = (round(position[0] + size * 0.5),
              max(radius + 2, round(position[1] + size * 0.03)))
    badge = pygame.Surface((radius * 2 + 8, radius * 2 + 8), pygame.SRCALPHA)
    middle = radius + 4
    pygame.draw.circle(badge, (13, 15, 8, 244), (middle, middle), radius - 2)
    pulse = (1 + math.sin(now * (0.012 if turns == 1 else 0.006))) / 2

    for index in range(total):
        span = math.tau / total
        start = -math.pi / 2 + index * span
        outer = []
        inner = []
        for step in range(8):
            angle = start + span * (0.06 + step / 7 * 0.88)
            edge = radius + (step % 3 - 1) * 2
            outer.append((round(middle + math.cos(angle) * edge),
                          round(middle + math.sin(angle) * edge)))
            inner.append((round(middle + math.cos(angle) * (radius - 5)),
                          round(middle + math.sin(angle) * (radius - 5))))
        color = (*WARDEN_FIREFLY_COLOR, round(180 + pulse * 75)) if index < turns else (55, 59, 29)
        pygame.draw.polygon(badge, color, outer + inner[::-1])

    digit, shadow = _countdown_digit(turns, radius + 6)
    badge.blit(shadow, shadow.get_rect(center=(middle + 1, middle + 2)))
    badge.blit(digit, digit.get_rect(center=(middle, middle + 1)))
    surface.blit(badge, badge.get_rect(center=center))


def draw_enraged_warden(surface, position, size, enemy, now, seed, *, foreground=False):
    charging = warden_is_charging(enemy)
    turns = warden_blast_turns_left(enemy)
    total = warden_blast_charge_turns(enemy)
    strength = (total - turns + 1) / total if charging else 0.44
    for index in range(6 if foreground else 11):
        offset = index + (20 if foreground else 0)
        life = (now / (760 + offset * 41) + _unit(seed, offset + 100)) % 1
        opacity = math.sin(life * math.pi) * strength
        x = position[0] + size * (0.19 + 0.62 * _unit(seed, offset + 210))
        x += math.sin(life * 4 + offset) * size * 0.09
        y = position[1] + size * (0.85 - life * (0.68 if charging else 0.54))
        point = (round(x), round(y))
        if foreground:
            length = round(size * (0.035 + strength * 0.063))
            fleck = pygame.Surface((length * 2, length * 2), pygame.SRCALPHA)
            pygame.draw.polygon(fleck, (*WARDEN_FIREFLY_CORE_COLOR, round(210 * opacity)), (
                (length, length * 2 - 1), (length - 2, length),
                (length + 3, 0), (length + 2, length),
            ))
            surface.blit(fleck, fleck.get_rect(center=point))
        else:
            radius = max(4, round(size * (0.10 + index % 3 * 0.023)))
            cloud = _fog_puff(radius, (48, 55, 21) if index % 3 == 0 else (13, 16, 9)).copy()
            cloud.set_alpha(round(205 * opacity))
            surface.blit(cloud, cloud.get_rect(center=point))

    if foreground and charging:
        _draw_countdown(surface, position, size, now, turns, total)
