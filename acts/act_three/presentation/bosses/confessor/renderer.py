import math

import pygame

from acts.act_three.enemies.confessor.settings import (
    DEATH_COLLAPSE_MS, LINES, PRISONER_RELEASE_MS, PRISONER_RELEASE_START_MS, TORMENT_CYCLE_MS,
)
from acts.act_three.presentation.bosses.confessor.assets import frame
from acts.act_three.presentation.bosses.confessor.aura import draw_aura, draw_aura_front
from acts.act_three.presentation.bosses.confessor.buffers import effect_surface
from acts.act_three.presentation.bosses.confessor.hud import draw_health
from acts.act_three.presentation.bosses.confessor.cinematics import draw_screen_effect
from acts.act_three.presentation.dialogue_panel import draw_dialogue_panel
from acts.act_three.presentation.enemies.combat_visibility import register_enemy_overlay
from acts.act_three.presentation.enemies.directional import world_position
from presentation.layout import ACT_THREE_TILE_SIZE


def _blit(context, sprite, cell, offset=(0, 0), alpha=255):
    size = ACT_THREE_TILE_SIZE
    position = (round(cell[0] * size - context.camera_x + offset[0]),
                round(cell[1] * size - context.camera_y + offset[1]))
    if alpha != 255:
        sprite = sprite.copy()
        sprite.set_alpha(alpha)
    context.view_surface.blit(sprite, position)
    return position


def draw_actors(context, assets, now):
    encounter = context.floor.confessor_encounter
    if encounter is None:
        return
    enemy = encounter["enemy"]
    home = encounter["home"]
    scene = encounter["scene"]
    elapsed = encounter["elapsed"]
    size = ACT_THREE_TILE_SIZE
    top = home[0], home[1] - 1
    if scene == "death":
        releasing = elapsed >= PRISONER_RELEASE_START_MS
        prisoner = frame(assets, "prisoner_release", elapsed - PRISONER_RELEASE_START_MS,
                         PRISONER_RELEASE_MS, loop=False) if releasing else frame(assets, "prisoner_idle", now)
        _blit(context, prisoner, home)
        if elapsed < DEATH_COLLAPSE_MS + 350:
            sprite = frame(assets, "death", elapsed, DEATH_COLLAPSE_MS, loop=False)
            alpha = round(255 * max(0, min(1, (DEATH_COLLAPSE_MS + 350 - elapsed) / 350)))
            _blit(context, sprite, (enemy.column, enemy.row), alpha=alpha)
        return
    if encounter["phase"] == "complete":
        _blit(context, frame(assets, "prisoner_release", PRISONER_RELEASE_MS, PRISONER_RELEASE_MS, loop=False), home)
        return
    if scene in ("separate", "release"):
        _blit(context, frame(assets, "separation", elapsed, 1100, loop=False), top)
        return
    if scene in ("resist", "recapture"):
        rush_start = 900 if scene == "resist" else 300
        rush_end = rush_start + 650
        if elapsed < rush_end:
            _blit(context, frame(assets, "prisoner_resist", now, 1100), home)
            progress = max(0, min(1, (elapsed - rush_start) / 650))
            _draw_rush(context, assets, encounter, progress, now)
        else:
            _blit(context, frame(assets, "separation", elapsed - rush_end, 1000,
                                 loop=False, reverse=True), top)
        return
    if encounter["phase"] in ("torment", "warned", "capture") or scene == "warning":
        position = (round(home[0] * size - context.camera_x), round((home[1] - 1) * size - context.camera_y))
        sprite = frame(assets, "torment", now, TORMENT_CYCLE_MS)
        draw_aura(context, encounter, sprite, now, position, attached=True)
        _blit(context, sprite, top)
        draw_aura_front(context, encounter, sprite, now, position, attached=True)
        if encounter["phase"] == "capture":
            register_enemy_overlay(context, enemy, sprite, position)
        return
    prisoner = encounter["prisoner"]
    prisoner_elapsed = now if prisoner.endswith("idle") else now - encounter["prisoner_at"]
    _blit(context, frame(assets, prisoner, prisoner_elapsed, 1050,
                         loop=prisoner.endswith("idle")), home)
    direction = encounter["direction"]
    name, animation_elapsed, duration, loop = f"idle_{direction}", now, 1300, True
    if 0 <= now - enemy.hit_animation_started_at < 400:
        name, animation_elapsed, duration, loop = f"hit_{direction}", now - enemy.hit_animation_started_at, 400, False
    elif 0 <= now - enemy.attack_animation_started_at < 650:
        name, animation_elapsed, duration, loop = f"attack_{direction}", now - enemy.attack_animation_started_at, 650, False
    sprite = frame(assets, name, animation_elapsed, duration, loop)
    wx, wy = world_position(enemy, now, 320, size)
    hover = math.sin(now / 260) * size * .025
    draw_aura(context, encounter, sprite, now, (round(wx - context.camera_x), round(wy - context.camera_y + hover)))
    position = _blit(context, sprite, (wx / size, wy / size), (0, hover))
    draw_aura_front(context, encounter, sprite, now, position)
    if enemy.health > 0:
        register_enemy_overlay(context, enemy, sprite, position)
        if enemy.stun_turns > 0:
            layer = effect_surface("stun", context.view_surface.get_size())
            layer.fill((0, 0, 0, 0))
            for index in range(3):
                angle = now / 200 + index * math.tau / 3
                point = (round(position[0] + size * .5 + math.cos(angle) * size * .22),
                         round(position[1] + size * .13 + math.sin(angle) * size * .06))
                pygame.draw.circle(layer, (194, 153, 167, 180), point, 2)
            context.view_surface.blit(layer, (0, 0))


def _draw_rush(context, assets, encounter, progress, now):
    origin = encounter["rush_origin"]
    target = encounter["home"]
    size = ACT_THREE_TILE_SIZE
    if progress < .2:
        _blit(context, frame(assets, "idle_up", now), origin,
              offset=(0, -progress * size), alpha=round(255 * (1 - progress / .2)))
    if progress <= 0:
        return
    layer = effect_surface("rush", context.view_surface.get_size())
    layer.fill((0, 0, 0, 0))
    for index in range(26):
        t = max(0, progress - index * .016)
        bend = math.sin(t * math.pi) * .3
        x = (origin[0] + (target[0] - origin[0]) * t + .5 + bend) * size - context.camera_x
        y = (origin[1] + (target[1] - origin[1]) * t + .65) * size - context.camera_y
        radius = max(2, round(size * (.17 - index * .004)))
        pygame.draw.ellipse(layer, (20, 10, 26, max(0, 230 - index * 8)),
                            (round(x - radius), round(y - radius * .5), radius * 2, radius))
        if index % 3 == 0:
            pygame.draw.circle(layer, (113, 49, 83, max(0, 150 - index * 5)), (round(x), round(y)), 2)
    context.view_surface.blit(layer, (0, 0))


def draw_interface(screen, game_state, fonts, now):
    encounter = game_state.floor.confessor_encounter
    if encounter is None:
        return
    scene = encounter["scene"]
    draw_screen_effect(screen, encounter, now)
    if scene in LINES and game_state.dialogue.active and game_state.dialogue.track == f"confessor:{scene}":
        draw_dialogue_panel(screen, fonts, "prisoner", speaker_name="THE PRISONER", text=LINES[scene],
                            close_label="SPACE / CLICK - CONTINUE")
    if encounter["phase"] in ("torment", "warned", "complete") or scene in ("warning", "death"):
        return
    left, top, width = draw_health(screen, encounter, fonts["text"], now)
    if encounter["phase"] == "capture":
        remaining = encounter["capture_turns"]
        dealt = encounter["capture_damage"]
        required = encounter["capture_required"]
        message = f"BREAK ITS HOLD: {dealt}/{required} DAMAGE  |  {remaining} TURNS"
        text = fonts["text"].render(message, True, (233, 174, 174))
        screen.blit(text, text.get_rect(midtop=(left + width // 2, top)))
        line_y = top + text.get_height() + 6
        pygame.draw.rect(screen, (42, 25, 44), (left, line_y, width, 4))
        pygame.draw.rect(screen, (178, 106, 125), (left, line_y,
                         round(width * remaining / max(1, encounter["capture_total"])), 4))
