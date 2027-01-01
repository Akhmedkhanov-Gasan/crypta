import math

import pygame

from acts.act_three.enemies.penitent_blade.encounter import CLONE_ATTACKS, GRAB_RELEASE_MS, TYPE, throw_elapsed
from acts.act_three.enemies.penitent_blade.settings import LONG_THRUST, SCATTER_CUT, SIDESTEP_CUT
from acts.act_three.presentation.berserker.effect_brushes import crescent, mist
from acts.act_three.presentation.enemies.directional import movement_direction
from acts.act_three.presentation.enemies.penitent_storm import IMPACT_MS, draw_discharge
from presentation.layout import ACT_THREE_TILE_SIZE


SIZE = ACT_THREE_TILE_SIZE
DIRECTIONS = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}
TRAIL_MS = 1080
WAVE_TINT = (183, 163, 136)
CUT_PALETTE = ((34, 31, 26), (109, 86, 64), (196, 160, 114))
GUARD_COLORS = ((43, 30, 24), (126, 79, 51), (191, 134, 91))
FRENZY_COLORS = ((53, 23, 28), (140, 55, 62), (199, 102, 104))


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


def _draw_warning(layer, center, direction, colors, seed, age, *, narrow, wave):
    shadow, rim, glint = colors
    side = pygame.Vector2(-direction.y, direction.x)
    growth = 1 - (1 - min(1, age / 235)) ** 2
    phase = seed % 430
    pulse = .5 + .5 * math.sin((age + phase) / (82 if wave else 128))
    length = SIZE * (.28 + growth * .115)
    spread = SIZE * (.12 if narrow else .22)
    mist(layer, center, SIZE * .38, shadow, .78 + pulse * .18)
    spine, upper, lower = [], [], []
    for index in range(9):
        t = index / 8
        taper = math.sin(t * math.pi) ** .72
        tooth = seed * .39 + index * 7.47
        point = center + direction * (length * (2 * t - 1)) + side * spread * .34 * math.sin(tooth)
        spine.append(point)
        upper.append(point + side * spread * taper * (.66 + .29 * math.sin(tooth * 1.61)))
        lower.append(point - side * spread * taper * (.56 + .34 * math.cos(tooth * 1.39)))
    pygame.draw.polygon(layer, (*shadow, round(150 + 52 * pulse)), upper + lower[::-1])
    pygame.draw.lines(layer, (*rim, 165), False, spine, 2)
    period = 480 if wave else 710
    sweep = ((age + phase) % period) / period * 8
    for index in range(8):
        intensity = max(0, 1 - abs(index + .5 - sweep) / 2.75)
        pygame.draw.line(layer, (*glint, round(103 + 130 * intensity)), spine[index], spine[index + 1])
    for index, bank in ((1, lower), (4, upper), (6, lower)):
        start = bank[index]
        branch = start - spine[index + 1]
        end = start + branch * .47 + direction * SIZE * .042
        elbow = start.lerp(end, .58) - direction * SIZE * .037
        pygame.draw.lines(layer, (*rim, round(132 + 53 * pulse)), False, (spine[index], elbow, end), 2)
        pygame.draw.line(layer, (*glint, round(85 + 111 * pulse)), end, end + direction * SIZE * .032)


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
    sidestep = mode == SIDESTEP_CUT
    colors = FRENZY_COLORS if enemy.second_phase_announced else GUARD_COLORS
    fx = pygame.Surface(context.view_surface.get_size(), pygame.SRCALPHA)
    for cell in enemy.attack_targets:
        if cell not in floor.visible_cells:
            continue
        center = _center(context, cell)
        direction = pygame.Vector2(DIRECTIONS[directions.get(cell, front)])
        seed = cell[0] * 83 + cell[1] * 127
        if mode == SCATTER_CUT:
            direction.rotate_ip((seed % 5 - 2) * 17)
        _draw_warning(fx, center, direction, colors, seed, age, narrow=mode == LONG_THRUST, wave=wave)
        if sidestep:
            angle = math.atan2(direction.y, direction.x)
            sweep = .82 + .25 * math.sin((age + seed % 430) / 175)
            crescent(fx, center, SIZE * .32, angle + sweep, 1.43, SIZE * .058,
                     .70, palette=colors, flatten=.83)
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
    throwing = gate.get("phase") == "throw"
    if not active and not throwing:
        return
    fx = pygame.Surface(context.view_surface.get_size(), pygame.SRCALPHA)
    if throwing:
        throw = gate["throw"]
        cell = tuple(throw["start"])
        if cell in floor.visible_cells:
            draw_discharge(fx, _center(context, cell), pygame.Vector2(DIRECTIONS[throw["direction"]]),
                           throw_elapsed(gate, now) - GRAB_RELEASE_MS, cell[0] + cell[1])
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
        if (not strike["second"] and mode not in ("penitent_feint", LONG_THRUST, SIDESTEP_CUT, SCATTER_CUT)
                and tuple(strike["origin"]) in floor.visible_cells):
            center = _center(context, strike["origin"])
            span = max((abs(cell[0] - strike["origin"][0]) + abs(cell[1] - strike["origin"][1])
                        for cell in strike["targets"]), default=1)
            reach = SIZE * min(span, 3.7)
            narrow = mode in ("penitent_verdict", "penitent_lunge", "penitent_grab")
            _ribbon(fx, center, direction, reach, progress, opacity, narrow)
        if strike["second"] and mode not in CLONE_ATTACKS and tuple(strike["origin"]) in floor.visible_cells:
            hand = _center(context, strike["origin"]) + direction * SIZE * .28
            draw_discharge(fx, hand, direction, age - IMPACT_MS, strike["started_at"] % 13, .63)
        split_directions = {tuple(target): DIRECTIONS[facing] for _, target, facing in split.get("strikes", ())}
        exposed = split.get("exposed", split.get("anchored"))
        damage_cells = {tuple(cell) for cell in split.get("damage_cells", ())}
        for index, cell in enumerate(strike["targets"]):
            if tuple(cell) not in floor.visible_cells:
                continue
            impact = min(1, max(0, (age - 335) / 460))
            if impact == 0:
                continue
            center = _center(context, cell)
            facing = pygame.Vector2(split_directions.get(tuple(cell), direction))
            if mode in CLONE_ATTACKS:
                if exposed:
                    is_real = tuple(cell) in damage_cells
                else:
                    is_real = mode == "penitent_onslaught" or tuple(cell) == tuple(split.get("real", ()))
                flash = opacity if is_real else opacity // 3
                _ribbon(fx, center - facing * SIZE * .25, facing, SIZE * .78, progress, flash, False)
                _edge(fx, center, facing, SIZE * (.58 + impact * .24), SIZE * .075, flash)
            else:
                flash = opacity
                if mode == LONG_THRUST:
                    point = center + direction * SIZE * (progress - .5) * .24
                    _edge(fx, point, direction, SIZE * .77, SIZE * .065 * (1 - impact), flash)
                if mode == SIDESTEP_CUT:
                    angle = math.atan2(direction.y, direction.x)
                    crescent(fx, center, SIZE * .38, angle + .2 + impact * 1.55, 1.95, SIZE * .14,
                             opacity / 175, palette=CUT_PALETTE, flatten=.82)
                if mode == SCATTER_CUT:
                    seed = cell[0] * 83 + cell[1] * 127
                    slash = direction.rotate((seed % 5 - 2) * 17)
                    _ribbon(fx, center - slash * SIZE * .22, slash, SIZE * .53, impact, flash, False)
            if strike["second"] and (mode != "penitent_onslaught" or index % 2 == 0):
                draw_discharge(fx, center, facing, age - IMPACT_MS, cell[0] * 7 + cell[1], .72)
            for spark in range(5):
                angle = spark * 2.4 + cell[0] * 5 + cell[1]
                drift = pygame.Vector2(math.cos(angle), math.sin(angle) * .57)
                point = center + drift * SIZE * (.11 + impact * (.26 + .035 * spark))
                pygame.draw.line(fx, (158 + spark * 10, 114 + spark * 9, 77 + spark * 9, flash),
                                 point, point - drift * SIZE * (.035 + (1 - impact) * .065), 1)
    context.view_surface.blit(fx, (0, 0))
