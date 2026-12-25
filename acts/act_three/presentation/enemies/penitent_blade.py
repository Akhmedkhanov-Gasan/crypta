import math
import pygame
import resource_store as resources

from acts.act_three.enemies.penitent_encounter import (
    CLONE_ATTACKS, DRAW_MS, GET_UP_MS, GRAB_FRAME_MS, GRAB_MS, GRAB_RELEASE_MS, GRAB_RUSH_MS, KNEEL_MS, RISE_MS,
    TURN_MS, throw_elapsed,
)
from acts.act_three.presentation.enemies.directional import movement_direction, world_position
from acts.act_three.presentation.enemies.combat_visibility import register_enemy_overlay
from acts.act_three.presentation.enemies.penitent_effects import (
    WAVE_TINT, draw_blink_afterimages, draw_swing_echoes, wave_opacity,
)
from acts.act_three.presentation.enemies.penitent_storm import IMPACT_MS, draw_ash, impact_strength
from presentation.layout import ACT_THREE_TILE_SIZE, ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y


def load_assets(assets, directory, size):
    root = directory / "bosses" / "the_penitent_blade"
    def load(key, folder):
        images = (resources.load_image(path).convert_alpha() for path in sorted(resources.glob_resources(folder, "*.png")))
        assets[f"penitent_{key}"] = tuple(
            pygame.transform.scale(image, (round(image.get_width() * size / 64), round(image.get_height() * size / 64)))
            for image in images
        )

    for action in ("idle", "walk", "attack", "blink", "death", "ready", "combo_attack", "draw"):
        for direction in ("down", "left", "right", "up"):
            phase_two = {
                "ready": ("idle", "idle_phase_2"),
                "combo_attack": ("phase_2_low_guard_attack", "phase_2_low_guard_attack"),
                "draw": ("phase_2_transition", "phase_2_transition"),
            }
            if action in phase_two:
                kind, prefix = phase_two[action]
                folder = root / "phase_02" / kind / f"{prefix}_{direction}"
            elif action == "death":
                folder = root / "death" / f"death_{direction}"
            else:
                folder = root / "phase_01" / action / f"{action}_{direction}"
            load(f"{action}_{direction}", folder)
    load("turn_right", root / "phase_01" / "turn_left_to_right")
    for direction in ("left", "right"):
        side = root / "phase_02" / "phase_2_grab_throw" / direction
        suffix = "_right" if direction == "right" else ""
        for subclass in ("assassin", "archer", "berserker", "paladin", "warlock", "summoner"):
            folder_class = "assasin" if subclass == "assassin" else subclass
            load(f"grab_{subclass}_{direction}", side / f"phase_2_grab_throw_{folder_class}{suffix}")
            load(f"get_up_{subclass}_{direction}", side / f"{subclass}_get_up{suffix}")


def _sequence(assets, action, direction):
    return assets.get(f"penitent_{action}_{direction}") or assets.get(f"penitent_{action}_down", ())


def camera_shake(floor, now):
    strength = 0.0
    for enemy in floor.enemies:
        if enemy.type != "the_penitent_blade" or not enemy.second_phase_announced or enemy.health <= 0:
            continue
        wave = enemy.attack_effect_mode == "penitent_onslaught"
        if (enemy.column, enemy.row) not in floor.visible_cells and not (
            wave and any(cell in floor.visible_cells for cell in enemy.attack_effect_positions)
        ):
            continue
        elapsed = now - enemy.attack_animation_started_at - IMPACT_MS
        if enemy.attack_effect_mode in ("penitent_combo", "penitent_verdict", "penitent_feint", "penitent_grab", "penitent_onslaught"):
            strength = max(strength, (7 if wave else 5) * impact_strength(elapsed))
    gate = floor.penitent_gate
    if gate and gate.get("phase") == "throw":
        elapsed = throw_elapsed(gate, now) - GRAB_RELEASE_MS
        strength = max(strength, 5 * impact_strength(elapsed))
    return round(math.sin(now * .095) * strength), round(math.cos(now * .12) * strength * .65)


def draw_boss_health(screen, floor, font):
    gate = floor.penitent_gate
    if not gate or gate.get("phase") not in ("first", "kneel", "vow", "rise", "draw", "second", "throw", "farewell", "dying"):
        return
    enemy = next((item for item in floor.enemies if item.type == "the_penitent_blade"), None)
    if enemy is None:
        return
    width, height = min(470, ACT_THREE_VIEW_WIDTH - 100), 13
    center = ACT_THREE_VIEW_X + ACT_THREE_VIEW_WIDTH // 2
    top = ACT_THREE_VIEW_Y + 51
    border = pygame.Rect(center - width // 2, top, width, height)
    title = font.render(enemy.name, True, (218, 199, 168))
    screen.blit(title, title.get_rect(midbottom=(center, top - 6)))
    pygame.draw.rect(screen, (15, 11, 10), border.inflate(6, 6))
    pygame.draw.rect(screen, (111, 91, 69), border.inflate(4, 4), 1)
    pygame.draw.rect(screen, (37, 26, 23), border)
    fill = round(width * max(0, min(1, enemy.health / max(1, enemy.max_health))))
    if fill:
        color = (133, 95, 62) if enemy.second_phase_announced or gate.get("phase") == "draw" else (111, 73, 59)
        if gate.get("enraged"):
            color = (148, 72, 50)
        pygame.draw.rect(screen, color, (border.x, border.y, fill, height))
        pygame.draw.line(screen, (161, 130, 92), border.topleft, (border.x + fill - 1, border.y))


def _grab_sprite(assets, gate, direction, elapsed):
    subclass = gate["throw"].get("subclass", "assassin")
    frames = _sequence(assets, f"grab_{subclass}", direction)
    return frames[min(len(frames) - 1, elapsed // GRAB_FRAME_MS)] if frames else None


def player_throw_sprite(context, assets, game_state, sprite, position, now):
    gate = context.floor.penitent_gate
    if gate is None or gate.get("phase") != "throw":
        return sprite, position
    elapsed = throw_elapsed(gate, now)
    frame = elapsed // GRAB_FRAME_MS
    throw = gate["throw"]
    direction = throw["direction"]
    size = ACT_THREE_TILE_SIZE
    if frame < 4:
        return sprite, position
    if frame < 8:
        return pygame.Surface((size, size), pygame.SRCALPHA), position
    x, y = throw["destination"]
    if elapsed < GRAB_MS:
        combined = _grab_sprite(assets, gate, direction, elapsed)
        if combined is None:
            return sprite, position
        progress = min(1, (frame - 7) / 5)
        ox, oy = throw["start"]
        x, y = ox + (x - ox) * progress, oy + (y - oy) * progress
        half = 0 if direction == "left" else size
        if combined.get_width() < size * 2:
            return sprite, position
        sprite = combined.subsurface((half, combined.get_height() - size, size, size))
    else:
        subclass = game_state.player.subclass or "assassin"
        frames = _sequence(assets, f"get_up_{subclass}", direction)
        if not frames:
            return sprite, position
        sprite = frames[min(len(frames) - 1, (elapsed - GRAB_MS) * len(frames) // GET_UP_MS)]
    return sprite, (round(x * size - context.camera_x), round(y * size - context.camera_y))


def draw_penitent(context, assets, enemy, now):
    size = ACT_THREE_TILE_SIZE
    direction = enemy.penitent_direction
    action, frame = ("ready" if enemy.second_phase_announced else "idle"), now // 150
    gate = context.floor.penitent_gate or {}
    phase = gate.get("phase")
    clock = throw_elapsed(gate, now) if phase == "throw" else max(0, now - gate.get("started_at", now))
    elapsed = now - enemy.attack_animation_started_at
    blinking = enemy.penitent_blink_started_at >= 0 and 0 <= now - enemy.penitent_blink_started_at < 480
    trails = gate.get("strike_trails", ())
    strike = trails[-1] if trails else None
    cycle = gate.get("onslaught_cycle", {})
    pressure_stage = cycle.get("stage")
    resting = pressure_stage in ("kneeling", "recovery", "rising")
    stagger_age = max(0, now - cycle.get("started_at", now))
    in_wave = pressure_stage in ("mobile", "exposed")
    clone_plan = (strike.get("clone_plan") or {}) if strike else {}
    exposed_strike = clone_plan.get("exposed", clone_plan.get("anchored"))
    attacking = (phase in (None, "first", "second") and enemy.attack_animation_started_at > 0 and 0 <= elapsed < 840
                 and (strike is None or tuple(strike["origin"]) == (enemy.column, enemy.row))
                 and (enemy.attack_effect_mode != "penitent_onslaught" or exposed_strike)
                 and enemy.attack_animation_started_at >= max(enemy.penitent_blink_started_at, enemy.movement_animation_started_at))
    moving = enemy.movement_origin is not None and 0 <= now - enemy.movement_animation_started_at < 320
    if phase == "turn":
        action, direction, frame = "turn", "right", clock * 8 // TURN_MS
    elif phase in ("kneel", "vow", "rise"):
        action, direction = "death", "down"
        if phase == "kneel":
            frame = min(4, clock * 5 // KNEEL_MS)
        elif phase == "rise":
            frame = max(0, 4 - clock * 5 // RISE_MS)
        else:
            frame = 4
    elif phase == "draw":
        action, direction, frame = "draw", "down", clock * 8 // DRAW_MS
    elif phase == "farewell":
        action, frame = "ready", 0
    elif enemy.health <= 0:
        action, direction = "death", "down"
        frame = max(0, now - enemy.death_animation_started_at) // 110 if enemy.death_animation_started_at >= 0 else 15
    elif resting:
        action, direction, frame = "death", "down", 4
        if pressure_stage == "kneeling":
            frame = min(4, stagger_age * 5 // KNEEL_MS)
        elif pressure_stage == "rising":
            frame = max(0, 4 - stagger_age * 5 // RISE_MS)
    elif attacking:
        if strike is not None:
            direction = strike["direction"]
        action = "combo_attack" if enemy.second_phase_announced else "attack"
        frames = _sequence(assets, action, direction)
        frame = elapsed * len(frames) // 840
    elif blinking:
        action, direction = ("ready" if enemy.second_phase_announced else "blink"), movement_direction(enemy)
        frame = (now - enemy.penitent_blink_started_at) // 60
    elif moving and not enemy.second_phase_announced:
        action, direction, frame = "walk", movement_direction(enemy), (now - enemy.movement_animation_started_at) // 40
    frames = _sequence(assets, action, direction)
    if not frames:
        frames = _sequence(assets, "idle", direction)
    if not frames:
        return
    index = frame % len(frames) if action in ("idle", "ready", "walk") else min(len(frames) - 1, frame)
    sprite = frames[index]
    x, y = world_position(enemy, now, 320, size)
    if blinking or attacking or phase in ("throw", "farewell", "dying", "complete"):
        x, y = enemy.column * size, enemy.row * size
    if phase == "throw" and clock < GRAB_RUSH_MS:
        origin = gate["throw"].get("rush_origin")
        if origin is not None:
            t = clock / GRAB_RUSH_MS
            x = (origin[0] + (enemy.column - origin[0]) * (1 - (1 - t) ** 2)) * size
    x, y = x - context.camera_x, y - context.camera_y
    if phase == "throw" and clock // GRAB_FRAME_MS < 12:
        direction = gate["throw"]["direction"]
        combined = _grab_sprite(assets, gate, direction, clock)
        if combined is not None and combined.get_width() >= size * 2:
            if clock // GRAB_FRAME_MS >= 8:
                half = size if direction == "left" else 0
                sprite = combined.subsurface((half, combined.get_height() - size, size, size))
            else:
                sprite = combined
    offset_x = size - sprite.get_width() if direction == "left" else 0
    offset_y = size - sprite.get_height()
    split = enemy.health > 0 and (enemy.prepared_attack_mode == "penitent_feint"
                                  or enemy.attack_effect_mode == "penitent_feint" and 0 <= elapsed < 700)
    if enemy.health > 0 and in_wave:
        sprite = sprite.copy()
        sprite.fill(WAVE_TINT, special_flags=pygame.BLEND_RGB_MULT)
        age = max(0, now - enemy.attack_telegraph_visible_at)
        waves = cycle.get("waves_completed", 0)
        progress = waves - max(0, 1 - age / 220) if waves else 0
        sprite.set_alpha(wave_opacity(age, (enemy.column, enemy.row), clarity=min(42, progress * 7)))
    elif enemy.health > 0 and pressure_stage == "kneeling":
        sprite = sprite.copy()
        sprite.set_alpha(round(165 + 90 * min(1, stagger_age / KNEEL_MS)))
    elif enemy.health > 0 and not resting and (split or blinking and enemy.second_phase_announced and not attacking):
        sprite = sprite.copy()
        sprite.set_alpha(0 if split else (70 if blinking and now - enemy.penitent_blink_started_at < 220 else 210))
    if enemy.health > 0:
        draw_blink_afterimages(context, assets, enemy, now)
        if enemy.second_phase_announced and not split and not resting and phase == "second":
            if not in_wave:
                intensity = .58 if gate.get("enraged") else .38
                draw_ash(context.view_surface, (x, y), now, intensity + impact_strength(elapsed - IMPACT_MS) * .22)
            for strike in trails:
                if strike["second"] and strike["mode"] not in CLONE_ATTACKS:
                    sx, sy = strike["origin"]
                    frames = _sequence(assets, "combo_attack", strike["direction"])
                    if frames:
                        draw_swing_echoes(context, frames, strike["direction"],
                                          (sx * size - context.camera_x, sy * size - context.camera_y),
                                          now - strike["started_at"])
    context.view_surface.blit(sprite, (x + offset_x, y + offset_y))
    if enemy.health <= 0:
        return
    if phase not in ("waiting", "turn", "intro") and not split and not in_wave:
        register_enemy_overlay(context, enemy, sprite, (x + offset_x, y + offset_y))
