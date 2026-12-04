import math
import random
from functools import lru_cache

import pygame

from acts.act_three.enemies.confessor.settings import DEATH_COLLAPSE_MS
from acts.act_three.presentation.bosses.confessor.attacks import draw_impact, draw_telegraph
from acts.act_three.presentation.bosses.confessor.buffers import effect_surface, terrain_layers
from acts.act_three.presentation.bosses.confessor.fractures import draw_fractures, draw_static_fractures
from acts.act_three.presentation.bosses.confessor.cinematics import draw_death
from acts.act_three.presentation.bosses.confessor.terrain_links import draw_links
from presentation.layout import ACT_THREE_TILE_SIZE


def _center(context, cell):
    size = ACT_THREE_TILE_SIZE
    return ((cell[0] + 0.5) * size - context.camera_x, (cell[1] + 0.66) * size - context.camera_y)


@lru_cache(maxsize=256)
def _dark_patch(size, seed):
    rng = random.Random(seed)
    surface = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
    for layer in range(5):
        points = []
        for index in range(40):
            angle = index * math.tau / 40
            radius = size * (0.50 - layer * 0.045) * rng.uniform(0.84, 1.16)
            points.append((size + math.cos(angle) * radius, size + math.sin(angle) * radius * 0.85))
        color = (71, 39, 71, 26) if layer == 0 else (10 + layer * 2, 7, 20 + layer * 2, 75 + layer * 29)
        pygame.draw.polygon(surface, color, points)
    for _ in range(28):
        x, y = rng.uniform(-0.47, 0.47) * size, rng.uniform(-0.39, 0.39) * size
        pygame.draw.circle(surface, (90, 49, 85, rng.randint(30, 85)), (round(size + x), round(size + y)), rng.randint(1, 2))
    return surface


def _wisps(surface, center, size, now, seed, strength=1.0):
    for index in range(3):
        phase = (now / (1100 + index * 95) + seed * .071 + index * .17) % 1
        angle = index * 2.399 + seed
        drift = math.sin(phase * math.pi) * size * .28
        x = center[0] + math.cos(angle + phase) * drift
        y = center[1] + math.sin(angle) * size * .18 - phase * size * .75
        alpha = round(math.sin(phase * math.pi) * 75 * strength)
        pygame.draw.ellipse(surface, (63, 39, 68, alpha), (round(x - 3), round(y - 6), 6, 13))
        pygame.draw.circle(surface, (151, 72, 92, alpha), (round(x), round(y)), 1)


def _dark_telegraph(layer, center, size, now, seed):
    pulse = .65 + .35 * math.sin(now / 140 + seed)
    color = (185, 87, 108, round(130 + pulse * 65))
    for ring in range(2):
        points = []
        for index in range(35):
            angle = index * math.tau / 34
            radius = size * (.32 + ring * .08 + math.sin(angle * 5 + seed + now / 700) * .035)
            points.append((center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius * .72))
        pygame.draw.aalines(layer, color, False, points)
    _wisps(layer, center, size * .7, now, seed, .7)


def draw_ground(context, now):
    encounter = context.floor.confessor_encounter
    if encounter is None or encounter["phase"] == "complete":
        return
    if encounter["scene"] == "death" and encounter["elapsed"] >= DEATH_COLLAPSE_MS:
        return
    impact = encounter.get("impact")
    impact_active = impact is not None and 0 <= now - impact["at"] < 950
    if not (encounter["darkness"] or encounter["fractures"] or encounter["hazard_pending"]
            or encounter.get("fracture_release") or encounter["enemy"].attack_targets
            or impact_active or encounter["phase"] == "capture"):
        return
    size = ACT_THREE_TILE_SIZE
    layers = terrain_layers(context.floor)
    settled = now - encounter.get("fracture_opened_at", -2000) >= 850
    signature = (frozenset(encounter["darkness"]), frozenset(encounter["fractures"]), settled)
    if layers.signature != signature:
        layers.static.fill((0, 0, 0, 0))
        draw_links(layers.context, layers.static, encounter, "darkness")
        if settled:
            draw_links(layers.context, layers.static, encounter, "fractures")
            draw_static_fractures(layers.static, encounter, size)
        for cell in sorted(encounter["darkness"]):
            center = _center(layers.context, cell)
            seed = cell[0] * 37 + cell[1] * 71
            layers.static.blit(_dark_patch(size, seed), (round(center[0] - size), round(center[1] - size)))
        layers.signature = signature
        layers.animation_token = None
    enemy = encounter["enemy"]
    pending = encounter["hazard_pending"]
    token = (now // 50, tuple(enemy.attack_targets), enemy.prepared_attack_mode,
             pending["at"] if pending else None, frozenset(encounter.get("fracture_release", ())),
             impact["at"] if impact else None, encounter["scene"], encounter["phase"])
    if layers.animation_token != token:
        layers.dynamic.fill((0, 0, 0, 0))
        _draw_animation(layers.context, layers.dynamic, encounter, now, settled)
        layers.animation_token = token
    alpha = round(255 * max(0, 1 - encounter["elapsed"] / DEATH_COLLAPSE_MS)) if encounter["scene"] == "death" else 255
    offset = -context.camera_x, -context.camera_y
    layers.static.set_alpha(alpha)
    layers.dynamic.set_alpha(alpha)
    context.view_surface.blit(layers.static, offset)
    context.view_surface.blit(layers.dynamic, offset)


def _draw_animation(context, layer, encounter, now, settled):
    size = ACT_THREE_TILE_SIZE
    for cell in sorted(encounter["darkness"]):
        seed = cell[0] * 37 + cell[1] * 71
        if seed % 4 != 0:
            continue
        center = _center(context, cell)
        _wisps(layer, center, size, now, seed)
    if not settled:
        draw_links(context, layer, encounter, "fractures")
    draw_fractures(context, layer, encounter, now)
    pending = encounter["hazard_pending"]
    if pending and pending["kind"] == "darkness":
        for cell in sorted(pending["cells"]):
            _dark_telegraph(layer, _center(context, cell), size, now, cell[0] * 37 + cell[1])
    enemy = encounter["enemy"]
    if enemy.health > 0 and encounter["scene"] is None:
        for cell in enemy.attack_targets:
            draw_telegraph(layer, _center(context, cell), size, now,
                           cell[0] * 31 + cell[1] * 13, enemy.prepared_attack_mode)
    draw_impact(layer, context, encounter.get("impact"), now)
    if encounter["phase"] == "capture":
        _wisps(layer, _center(context, encounter["home"]), size * 1.4, now, 41, 2.0)


def draw_storm(context, now):
    encounter = context.floor.confessor_encounter
    if encounter is None:
        return
    draw_death(context, encounter, now)
    if encounter["storm"] <= 0:
        return
    strength = encounter["storm"]
    width, height = context.view_surface.get_size()
    layer = effect_surface("storm", (width, height))
    layer.fill((9, 4, 15, round(strength * 55)))
    for index in range(round(65 * strength)):
        phase = (now / (2300 + index * 27) + index * .618) % 1
        x = (index * 137 + math.sin(phase * math.tau + index) * 75 - phase * width * .3) % width
        y = (index * 73 - phase * height * .8) % height
        alpha = round(math.sin(phase * math.pi) * 100 * strength)
        pygame.draw.ellipse(layer, (25, 15, 33, alpha), (round(x), round(y), 4 + index % 5, 2 + index % 3))
    context.view_surface.blit(layer, (0, 0))
