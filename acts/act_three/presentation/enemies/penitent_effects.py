import math

import pygame

from acts.act_three.enemies.penitent_encounter import CLONE_ATTACKS, TYPE
from acts.act_three.presentation.enemies.directional import movement_direction
from presentation.layout import ACT_THREE_TILE_SIZE


SIZE = ACT_THREE_TILE_SIZE
DIRECTIONS = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}
IMPACT_MS = 400
TRAIL_MS = 1080
WAVE_TINT = (183, 163, 136)


def _position(context, cell):
    return pygame.Vector2(cell[0] * SIZE - context.camera_x, cell[1] * SIZE - context.camera_y)


def _center(context, cell):
    return _position(context, cell) + (SIZE * .5, SIZE * .55)


def _ghost(surface, frame, position, alpha):
    ghost = frame.copy()
    ghost.fill(WAVE_TINT, special_flags=pygame.BLEND_RGB_MULT)
    ghost.set_alpha(max(0, min(255, round(alpha))))
    surface.blit(ghost, position)


def wave_opacity(age, cell, *, clarity=0):
    phase = (cell[0] * 83 + cell[1] * 127) % 430
    pulse = max(4, 13 - clarity / 5)
    return round(139 + clarity + pulse * math.sin((age + phase) / 125))


def _boss(floor):
    return next((enemy for enemy in floor.enemies if enemy.type == TYPE), None)


def _edge(surface, center, direction, span, thickness, alpha):
    forward = pygame.Vector2(direction)
    side = pygame.Vector2(-forward.y, forward.x)
    for spread, color in ((1.85, (62, 45, 37, alpha // 2)), (1, (162, 133, 101, alpha)),
                          (.24, (222, 204, 171, alpha))):
        points = (center - forward * span * .57,
                  center - forward * span * .30 - side * thickness * spread,
                  center + forward * span * .17 - side * thickness * spread * .74,
                  center + forward * span * .57,
                  center + forward * span * .17 + side * thickness * spread * .55)
        pygame.draw.polygon(surface, color, points)


def draw_telegraphs(context, now):
    floor = context.floor
    gate = floor.penitent_gate
    if not gate:
        return
    enemy = _boss(floor)
    if enemy is None or enemy.health <= 0 or not enemy.attack_targets or now < enemy.attack_telegraph_visible_at:
        return
    mode = enemy.prepared_attack_mode
    if not mode or not mode.startswith("penitent_"):
        return
    wave = mode == "penitent_onslaught"
    plan = gate.get("onslaught" if wave else "feint", {}) if mode in CLONE_ATTACKS else {}
    directions = {tuple(target): direction for _, target, direction in plan.get("strikes", ())}
    front = enemy.penitent_direction
    directions.update((tuple(cell), front) for cell in plan.get("damage_cells", ()))
    age = now - enemy.attack_telegraph_visible_at
    growth = min(1, age / 210)
    fx = pygame.Surface(context.view_surface.get_size(), pygame.SRCALPHA)
    for cell in enemy.attack_targets:
        if cell not in floor.visible_cells:
            continue
        center = _center(context, cell)
        direction = pygame.Vector2(DIRECTIONS[directions.get(cell, front)])
        side = pygame.Vector2(-direction.y, direction.x)
        phase = (cell[0] * 83 + cell[1] * 127) % 430 if wave else 0
        pulse = .5 + .5 * math.sin((age + phase) / (75 if wave else 115))
        width = SIZE * (.32 + growth * .10)
        height = SIZE * (.26 + growth * .07)
        rims = (center - direction * width, center - side * height,
                center + direction * width, center + side * height)
        pygame.draw.polygon(fx, (42, 28, 24, round(120 + pulse * 46)), rims)
        for a, b in zip(rims, (*rims[1:], rims[0])):
            pygame.draw.line(fx, (112, 81, 63, 178), a, a.lerp(b, .26), 1)
            pygame.draw.line(fx, (177, 142, 105, 210), a.lerp(b, .75), b, 1)
        period = 430 if wave else 660
        advance = ((age + phase) % period) / period
        for streak in range(3):
            point = center - direction * width * (1 - advance * 2) + side * ((streak - 1) * SIZE * .085)
            pygame.draw.line(fx, (169, 128, 91, round(115 * (1 - advance))), point,
                             point - direction * SIZE * (.10 + streak * .025), 1)
        span = SIZE * ((.35 if mode == "penitent_grab" else .48) + .10 * pulse)
        _edge(fx, center, direction, span, SIZE * (.06 if wave else .04), round(143 + 53 * pulse))
        if wave:
            _edge(fx, center, side, SIZE * .31, SIZE * .022, round(100 + 35 * pulse))
    context.view_surface.blit(fx, (0, 0))


def _draw_split(context, assets, plan, age, *, preparing):
    if not plan:
        return
    floor = context.floor
    real = tuple(plan.get("real", ()))
    standing = {tuple(cell) for cell, _ in plan.get("standing", ())}
    if preparing:
        for index, (cell, direction) in enumerate(plan.get("standing", ())):
            if tuple(cell) not in floor.visible_cells:
                continue
            frames = assets.get(f"penitent_ready_{direction}", ())
            if frames:
                frame = frames[((age + index * 170) // 140) % len(frames)]
                _ghost(context.view_surface, frame, _position(context, cell), wave_opacity(age, cell, clarity=10))
    for source, target, direction in plan.get("strikes", ()):
        if tuple(target) not in floor.visible_cells:
            continue
        stays = tuple(source) in standing
        if preparing and stays:
            continue
        ready = assets.get(f"penitent_ready_{direction}", ())
        swings = assets.get(f"penitent_combo_attack_{direction}", ())
        if not ready or not swings:
            continue
        start = _position(context, source)
        stop = _position(context, target)
        is_real = tuple(target) == real
        delay = (target[0] * 37 + target[1] * 57) % 95 if not real else 0
        swing_age = max(0, age - delay)
        progress = max(0, min(1, (swing_age - 150) / 325))
        if stays:
            progress = 0
        reveal = 0 if preparing else max(0, 1 - abs(swing_age - IMPACT_MS) / 220)
        if preparing:
            position = start.lerp(stop, .07 + .035 * math.sin((age + delay * 3) / 110))
            alpha = 138 + 14 * math.sin((age + delay * 3) / 125)
            if real:
                _ghost(context.view_surface, ready[0], position, alpha * .35)
            else:
                alpha = wave_opacity(age, source)
            _ghost(context.view_surface, ready[min(1, len(ready) - 1)], position, alpha)
            if is_real and age % 820 < 260:
                forward = pygame.Vector2(DIRECTIONS[direction])
                glint = position + (SIZE * .50, SIZE * .71) + forward * SIZE * .24
                pygame.draw.line(context.view_surface, (192, 172, 137), glint, glint + forward * SIZE * .10, 1)
        else:
            index = min(len(swings) - 1, swing_age * len(swings) // 820)
            alpha = 160 * (1 - age / TRAIL_MS)
            for echo in (2, 1):
                echo_progress = max(0, progress - echo * .2)
                _ghost(context.view_surface, swings[max(0, index - echo)], start.lerp(stop, echo_progress), alpha * .32)
            frame = swings[index]
            position = start.lerp(stop, progress * .87)
            if is_real and reveal > 0:
                frame = frame.copy()
                frame.set_alpha(round(alpha + reveal * 95))
                context.view_surface.blit(frame, position)
            else:
                _ghost(context.view_surface, frame, position, alpha)


def draw_blink_afterimages(context, assets, enemy, now):
    blink = now - enemy.penitent_blink_started_at
    if enemy.penitent_blink_started_at >= 0 and 0 <= blink < 430 and enemy.movement_origin is not None:
        key = "ready" if enemy.second_phase_announced else "idle"
        frames = assets.get(f"penitent_{key}_{movement_direction(enemy)}", ())
        if frames:
            start = _position(context, enemy.movement_origin)
            stop = _position(context, (enemy.column, enemy.row))
            for index, fraction in enumerate((.08, .31, .54, .77)):
                _ghost(context.view_surface, frames[index % len(frames)], start.lerp(stop, fraction),
                       (25 + index * 13) * (1 - blink / 430))


def draw_swing_echoes(context, frames, direction, position, age):
    if not 65 <= age < 920:
        return
    forward = pygame.Vector2(DIRECTIONS[direction])
    side = pygame.Vector2(-forward.y, forward.x)
    strength = min(1, (age - 65) / 130) * (1 - age / 920)
    position = pygame.Vector2(position)
    for index, delay in enumerate((170, 105, 55)):
        frame = min(len(frames) - 1, max(0, age - delay) * len(frames) // 840)
        jitter = math.sin(age / 29 + index * math.pi) * (2 - index * .45)
        sprite = frames[frame]
        anchor = position - forward * (2.4 - index * .55) + side * jitter
        anchor += (SIZE - sprite.get_width() if direction == "left" else 0, SIZE - sprite.get_height())
        _ghost(context.view_surface, sprite, anchor, (54 + index * 16) * strength)


def _ribbon(surface, center, direction, reach, progress, alpha, narrow):
    side = pygame.Vector2(-direction.y, direction.x)
    if narrow:
        tip = center + direction * reach * (.35 + progress * .65)
        _edge(surface, tip - direction * reach * .33, direction, reach * .75, SIZE * .06, alpha)
        return
    for offset, thickness, color in (
        (-.16, .12, (98, 66, 51, alpha // 2)),
        (.06, .074, (174, 135, 103, alpha)),
        (.16, .015, (228, 206, 172, alpha)),
    ):
        outer, inner = [], []
        for index in range(16):
            fraction = index / 15
            angle = -1.05 + (progress + offset) * 1.45 + fraction * 1.24
            taper = math.sin(fraction * math.pi) ** .8
            vector = direction * (math.cos(angle) * reach) + side * (math.sin(angle) * reach * .59)
            outer.append(center + vector)
            inner.append(center + vector * (1 - taper * thickness))
        pygame.draw.polygon(surface, color, outer + inner[::-1])


def draw_strikes(context, assets, now):
    floor = context.floor
    gate = floor.penitent_gate
    if not gate:
        return
    enemy = _boss(floor)
    if enemy is not None and enemy.health > 0 and enemy.prepared_attack_mode in CLONE_ATTACKS:
        plan = gate.get("feint" if enemy.prepared_attack_mode == "penitent_feint" else "onslaught")
        _draw_split(context, assets, plan, max(0, now - enemy.attack_telegraph_visible_at), preparing=True)
    active = [strike for strike in gate.get("strike_trails", ()) if 0 <= now - strike["started_at"] < TRAIL_MS]
    if not active:
        return
    fx = pygame.Surface(context.view_surface.get_size(), pygame.SRCALPHA)
    for strike in active:
        age = now - strike["started_at"]
        mode = strike["mode"]
        direction = pygame.Vector2(DIRECTIONS[strike["direction"]])
        split = strike.get("clone_plan", strike.get("feint")) or {}
        if mode in CLONE_ATTACKS:
            _draw_split(context, assets, split, age, preparing=False)
        if not 235 <= age < TRAIL_MS:
            continue
        progress = min(1, (age - 235) / 440)
        fade = min(1, (age - 235) / 135) * (1 - (age - 235) / (TRAIL_MS - 235)) ** 1.4
        opacity = round((239 if strike["second"] else 174) * fade)
        if not strike["second"] and mode != "penitent_feint" and tuple(strike["origin"]) in floor.visible_cells:
            center = _center(context, strike["origin"])
            span = max((abs(cell[0] - strike["origin"][0]) + abs(cell[1] - strike["origin"][1])
                        for cell in strike["targets"]), default=1)
            reach = SIZE * min(span, 3.7)
            narrow = mode in ("penitent_verdict", "penitent_lunge", "penitent_grab")
            _ribbon(fx, center, direction, reach, progress, opacity, narrow)
        split_directions = {tuple(target): DIRECTIONS[facing] for _, target, facing in split.get("strikes", ())}
        exposed = split.get("exposed", split.get("anchored"))
        damage_cells = {tuple(cell) for cell in split.get("damage_cells", ())}
        for cell in strike["targets"]:
            if tuple(cell) not in floor.visible_cells:
                continue
            impact = min(1, max(0, (age - 335) / 460))
            if impact == 0:
                continue
            center = _center(context, cell)
            if mode in CLONE_ATTACKS:
                if exposed:
                    is_real = tuple(cell) in damage_cells
                else:
                    is_real = mode == "penitent_onslaught" or tuple(cell) == tuple(split.get("real", ()))
                flash = opacity if is_real else opacity // 3
                facing = pygame.Vector2(split_directions.get(tuple(cell), direction))
                _ribbon(fx, center - facing * SIZE * .25, facing, SIZE * .78, progress, flash, False)
                _edge(fx, center, facing, SIZE * (.58 + impact * .24), SIZE * .075, flash)
            else:
                flash = opacity
            for index in range(5):
                angle = index * 2.4 + cell[0] * 5 + cell[1]
                drift = pygame.Vector2(math.cos(angle), math.sin(angle) * .57)
                point = center + drift * SIZE * (.11 + impact * (.26 + .035 * index))
                pygame.draw.line(fx, (158 + index * 10, 114 + index * 9, 77 + index * 9, flash),
                                 point, point - drift * SIZE * (.035 + (1 - impact) * .065), 1)
    context.view_surface.blit(fx, (0, 0))
