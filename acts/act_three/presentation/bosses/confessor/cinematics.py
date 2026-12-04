import math

import pygame

from acts.act_three.enemies.confessor.settings import DEATH_COLLAPSE_MS, PRISONER_RELEASE_START_MS
from acts.act_three.presentation.bosses.confessor.art import curve, dust, ribbon
from acts.act_three.presentation.bosses.confessor.buffers import effect_surface
from presentation.layout import ACT_THREE_TILE_SIZE


def camera_focus(encounter):
    home = encounter["home"][0], encounter["home"][1] - .4
    if encounter["scene"] != "death":
        return home
    enemy = encounter["enemy"]
    t = max(0, min(1, (encounter["elapsed"] - 1700) / 950))
    t = t * t * (3 - 2 * t)
    return enemy.column + (home[0] - enemy.column) * t, enemy.row + (home[1] - enemy.row) * t


def camera_shake(floor, now):
    encounter = floor.confessor_encounter
    if encounter is None:
        return 0, 0
    event = encounter.get("cast_effect")
    strength = 0
    if event is not None:
        elapsed = now - event["at"]
        if 0 <= elapsed < 900:
            strength = (2.8 if event["kind"] == "fractures" else 1.8) * (1 - elapsed / 900) ** 1.4
    if encounter["scene"] == "death":
        elapsed = encounter["elapsed"]
        strength = max(strength, 2.3 * math.sin(min(1, elapsed / DEATH_COLLAPSE_MS) * math.pi))
        release = elapsed - PRISONER_RELEASE_START_MS - 650
        if 0 <= release < 350:
            strength = max(strength, 1.5 * (1 - release / 350))
    return round(math.sin(now * .067) * strength), round(math.cos(now * .081) * strength * .65)


def draw_screen_effect(screen, encounter, now):
    event = encounter.get("cast_effect")
    amount = 0.0
    if event is not None:
        elapsed = (now - event["at"]) / 1000
        if 0 <= elapsed < 1:
            amount = math.sin(elapsed * math.pi) * .7
    if encounter["scene"] == "death":
        elapsed = encounter["elapsed"]
        if elapsed < DEATH_COLLAPSE_MS:
            amount = max(amount, math.sin(elapsed / DEATH_COLLAPSE_MS * math.pi) * .6)
    if amount <= 0:
        return
    width, height = screen.get_size()
    layer = effect_surface("cast", (width, height))
    layer.fill((19, 7, 28, round(32 * amount)))
    for index in range(10):
        side = -1 if index % 2 else 1
        x = 0 if side == 1 else width
        y = height * ((index // 2 + .5) / 5)
        reach = width * (.08 + .03 * math.sin(index + now / 280)) * amount
        points = curve(((x, y), (x + side * reach * .8, y - height * .06),
                        (x + side * reach * .4, y + height * .06), (x + side * reach, y)))
        ribbon(layer, points, height * .055 * amount, (31, 12, 42, round(145 * amount)))
        ribbon(layer, points, height * .008 * amount, (104, 52, 88, round(85 * amount)))
    screen.blit(layer, (0, 0))


def draw_death(context, encounter, now):
    if encounter["scene"] != "death":
        return
    elapsed = encounter["elapsed"]
    size = ACT_THREE_TILE_SIZE
    enemy = encounter["enemy"]
    center = ((enemy.column + .5) * size - context.camera_x,
              (enemy.row + .65) * size - context.camera_y)
    layer = effect_surface("death", context.view_surface.get_size())
    layer.fill((0, 0, 0, 0))
    p = min(1, elapsed / DEATH_COLLAPSE_MS)
    if elapsed < 2400:
        fade = max(0, 1 - elapsed / 2400)
        for arm in range(13):
            angle = arm * 2.399 + p * .7
            radius = size * (1.5 - p * .9)
            end = (center[0] + math.cos(angle) * radius,
                   center[1] + math.sin(angle) * radius * .6 - p * size * .9)
            points = curve((center, (center[0] + math.cos(angle + .7) * radius, center[1] - size * .6),
                            (end[0] + size * .2 * math.sin(arm), end[1] - size * .3), end))
            ribbon(layer, points, size * .13 * fade, (27, 12, 36, round(210 * fade)))
            ribbon(layer, points, size * .022 * fade, (161, 97, 129, round(190 * fade)))
        dust(layer, (center[0], center[1] - p * size * .4), size * (1 + p),
             elapsed, 57, count=54, intensity=fade * 1.5)
    release = elapsed - PRISONER_RELEASE_START_MS
    if 450 <= release < 1550:
        home = encounter["home"]
        origin = ((home[0] + .5) * size - context.camera_x, (home[1] + .58) * size - context.camera_y)
        t = (release - 450) / 1100
        for index in range(12):
            side = -1 if index % 2 else 1
            x = origin[0] + side * size * (.2 + t * (.35 + index % 3 * .1))
            y = origin[1] - math.sin(t * math.pi) * size * (.2 + index % 4 * .12)
            color = (157, 134, 130, round(220 * (1 - t)))
            pygame.draw.ellipse(layer, color, (round(x), round(y), 4 + index % 3, 3), 1)
        dust(layer, origin, size, release, 67, count=18, intensity=1 - t)
    context.view_surface.blit(layer, (0, 0))
