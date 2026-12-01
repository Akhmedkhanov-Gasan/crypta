import math

from acts.act_three.presentation.blood.art import FLOOR_VARIANTS, POOL_VARIANTS, SPRAY_VARIANTS
from acts.act_three.presentation.blood.state import BLOODLESS_ENEMY_TYPES, BloodDecal, BloodSpray, floor_blood
from game.events import GameEventType


def _can_bleed(enemy):
    return enemy.type not in BLOODLESS_ENEMY_TYPES


def _direction(origin, target, rng):
    if origin is not None:
        dx, dy = target[0] - origin[0], target[1] - origin[1]
        length = math.hypot(dx, dy)
        if length:
            return dx / length, dy / length
    angle = rng.uniform(0, math.tau)
    return math.cos(angle), math.sin(angle)


def _pool(visuals, owner, token, cell, footprint, started_at):
    if token in visuals.corpses:
        return
    visuals.corpses.add(token)
    width, height = footprint
    visuals.decals.append(BloodDecal(
        "pool", cell, (width * 0.5, height - 0.22),
        visuals.variant("pool", POOL_VARIANTS), visuals.rng.randrange(24),
        min(1.8, 1.1 + (max(width, height) - 1) * 0.5), started_at + 300, owner,
    ))


def record_blood_feedback(game_state, started_at):
    if game_state.floor.presentation_act != 3:
        return
    visuals = floor_blood(game_state)
    enemies = {enemy.name: enemy for enemy in game_state.floor.enemies}
    player_cell = (game_state.floor.player_column, game_state.floor.player_row)
    origins = {name: (enemy.column, enemy.row) for name, enemy in enemies.items()}
    origins["hero"] = player_cell
    for event in game_state.events:
        if visuals.seen.get(id(event)) is event:
            continue
        if event.type is GameEventType.HIT:
            if (event.amount or 0) <= 0 or event.data.get("blocked", False):
                continue
            if event.data.get("kind") in ("bleed", "burning", "poison", "blood_magic", "demon_form"):
                continue
            enemy = enemies.get(event.target)
            hero = event.target == "hero"
            if hero:
                if event.actor not in enemies:
                    continue
                cell = event.destination or player_cell
                width, height = 1, 1
                due_at = max(started_at, game_state.player.hit_animation_started_at)
            elif enemy is not None and _can_bleed(enemy):
                width, height = enemy.footprint_width, enemy.footprint_height
                cell = (enemy.column, enemy.row) if max(width, height) > 1 else event.destination or (enemy.column, enemy.row)
                hit_at = enemy.aftershock_hit_started_at if event.data.get("kind") == "aftershock" else enemy.hit_animation_started_at
                due_at = max(started_at, hit_at)
            else:
                continue
            direction = _direction(event.origin or origins.get(event.actor), cell, visuals.rng)
            scale = min(1.6, 0.9 + max(width, height) * 0.12 + bool(event.data.get("critical")) * 0.18)
            visuals.sprays.append(BloodSpray(
                cell, (width * 0.5, height * 0.47), direction,
                visuals.variant("spray", SPRAY_VARIANTS), scale, due_at, event.target,
            ))
            if not hero and visuals.rng.random() < 0.72:
                existing = [decal for decal in visuals.decals if decal.kind == "stain" and decal.cell == cell]
                if len(existing) >= 3:
                    visuals.decals.remove(existing[0])
                visuals.decals.append(BloodDecal(
                    "stain", cell,
                    (width * 0.5 + direction[0] * 0.1 + visuals.rng.uniform(-0.1, 0.1),
                     height - 0.24 + direction[1] * 0.05 + visuals.rng.uniform(-0.06, 0.06)),
                    visuals.variant("stain", FLOOR_VARIANTS),
                    (round(-math.degrees(math.atan2(direction[1], direction[0])) / 15) + visuals.rng.randrange(-2, 3)) % 24,
                    scale, due_at + 170, event.target,
                ))
        elif event.type is GameEventType.DEATH:
            enemy = enemies.get(event.actor)
            if enemy is not None and _can_bleed(enemy):
                death_at = max(started_at, enemy.death_animation_started_at)
                token = (enemy.name, enemy.death_animation_started_at, enemy.column, enemy.row)
                _pool(visuals, enemy.name, token, (enemy.column, enemy.row),
                      (enemy.footprint_width, enemy.footprint_height), death_at)
    if game_state.player.health <= 0:
        _pool(visuals, "hero", "hero", player_cell, (1, 1),
              max(started_at, game_state.player.death_animation_started_at))
    visuals.seen = {id(event): event for event in game_state.events}
    visuals.sprays[:] = [spray for spray in visuals.sprays if started_at - spray.started_at < 650][-40:]
    stains = [decal for decal in visuals.decals if decal.kind == "stain"][-160:]
    pools = [decal for decal in visuals.decals if decal.kind == "pool"][-128:]
    visuals.decals[:] = stains + pools
