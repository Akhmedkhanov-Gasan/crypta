import random

import pygame

from acts.act_three.enemies.confessor.geometry import cells, distance, neighbors, route
from acts.act_three.enemies.confessor.hazards import advance as advance_hazards, hurt, schedule
from acts.act_three.enemies.confessor.scenes import begin
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState


def _face(encounter, origin, target):
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    encounter["direction"] = ("left" if dx < 0 else "right") if abs(dx) > abs(dy) else ("up" if dy < 0 else "down")


def _move(game_state, enemy, target, retreat=False):
    encounter = enemy.confessor
    if enemy.binding_turns > 0:
        enemy.binding_turns -= 1
        return
    origin = enemy.column, enemy.row
    allowed = cells(encounter) - {encounter["home"], target}
    occupied = {(other.column, other.row) for other in game_state.floor.enemies if other is not enemy and other.health > 0}
    allowed -= occupied
    barriers = encounter["barriers"]
    options = [cell for cell in neighbors(origin) if cell in allowed and tuple(sorted((origin, cell))) not in barriers]
    if not options:
        return
    if retreat:
        destination = max(options, key=lambda cell: (distance(cell, target), -distance(cell, encounter["home"])))
    else:
        path = route(allowed, origin, set(neighbors(target)) & allowed, barriers)
        destination = path[1] if len(path) > 1 else min(options, key=lambda cell: distance(cell, target))
    _face(encounter, origin, destination)
    enemy.column, enemy.row = destination
    enemy.movement_origin = origin
    enemy.movement_animation_started_at = pygame.time.get_ticks()
    enemy.behavior_state = EnemyBehaviorState.CHASING
    game_state.emit(GameEvent(type=GameEventType.MOVE, actor=enemy.name, origin=origin,
                              destination=destination, data={"enemy_type": "confessor"}))


def _prepare(game_state, enemy, target):
    encounter = enemy.confessor
    origin = enemy.column, enemy.row
    _face(encounter, origin, target)
    count = encounter["attack_count"]
    encounter["attack_count"] += 1
    allowed = cells(encounter) - {encounter["home"]}
    if distance(origin, target) <= 2 and count % 3 != 2:
        mode = "claws"
        dx, dy = target[0] - origin[0], target[1] - origin[1]
        targets = {cell for cell in allowed if 0 < distance(cell, origin) <= 2
                   and (cell[0] - origin[0]) * dx + (cell[1] - origin[1]) * dy > 0}
    elif count % 2 == 0:
        mode = "grasp"
        targets = {target} | (set(neighbors(target)) & allowed)
    else:
        mode = "vortex"
        targets = {cell for cell in allowed if distance(cell, target) == 1} | {target}
        targets.discard(min(targets - {target}, key=lambda cell: distance(cell, origin), default=target))
    escapes = {cell for cell in neighbors(target) if cell in allowed - encounter["fractures"]
               and tuple(sorted((target, cell))) not in encounter["barriers"]}
    if escapes:
        targets.discard(max(escapes, key=lambda cell: (distance(cell, origin), cell)))
    enemy.attack_targets = sorted(targets)
    enemy.prepared_attack_mode = mode
    enemy.behavior_state = EnemyBehaviorState.PREPARING_ATTACK
    enemy.attack_telegraph_visible_at = pygame.time.get_ticks()


def take_turn(game_state, enemy):
    encounter = enemy.confessor
    if encounter is None or encounter["scene"] or encounter["phase"] not in ("combat", "capture"):
        return
    advance_hazards(game_state)
    if game_state.player.health <= 0 or encounter["pending"] or encounter["scene"]:
        return
    now = pygame.time.get_ticks()
    if encounter["phase"] == "capture":
        if encounter["capture_damage"] >= encounter["capture_required"] or encounter["death_pending"]:
            encounter["release_success"] = True
            begin(game_state, "release", now)
            return
        encounter["capture_turns"] -= 1
        if encounter["capture_turns"] <= 0:
            encounter["release_success"] = False
            begin(game_state, "release", now)
        return
    if encounter.pop("failed_darkness_pending", False):
        schedule(game_state, "darkness")
    if enemy.stun_turns > 0:
        enemy.stun_turns -= 1
        enemy.attack_targets = []
        enemy.prepared_attack_mode = None
        return
    from acts.act_three.combat.stun import finish_act_three_enemy_stun

    finish_act_three_enemy_stun(game_state, enemy)
    if enemy.madness_turns > 0:
        enemy.madness_turns -= 1
        enemy.attack_targets = []
        enemy.prepared_attack_mode = None
        return
    if encounter["recovery"] > 0:
        encounter["recovery"] -= 1
        if encounter["attack_count"] % 2 == 0:
            _move(game_state, enemy, (game_state.floor.player_column, game_state.floor.player_row), retreat=True)
        return
    hero = game_state.floor.player_column, game_state.floor.player_row
    if game_state.player.invisibility_turns > 0:
        enemy.attack_targets = []
        enemy.prepared_attack_mode = None
        return
    if enemy.prepared_attack_mode:
        mode = enemy.prepared_attack_mode
        positions = tuple(enemy.attack_targets)
        encounter["impact"] = {"mode": mode, "cells": positions, "at": now,
                                "origin": (enemy.column, enemy.row), "direction": encounter["direction"]}
        enemy.attack_animation_started_at = now
        game_state.emit(GameEvent(type=GameEventType.ATTACK, actor=enemy.name, target="hero",
                                  origin=(enemy.column, enemy.row), positions=positions,
                                  data={"enemy_type": "confessor", "mode": mode}))
        if hero in positions:
            from acts.act_three.abilities.paladin_runes import effective_dodge_chance
            from systems.player_combat import try_block_enemy_attack

            if random.random() < effective_dodge_chance(game_state.player):
                game_state.emit(GameEvent(type=GameEventType.DODGE, actor="hero", destination=hero))
            elif not try_block_enemy_attack(game_state, enemy.name, (enemy.column, enemy.row)):
                hurt(game_state, random.randint(10, 14) + (3 if "resist" in encounter["completed"] else 0), mode)
        enemy.attack_targets = []
        enemy.prepared_attack_mode = None
        enemy.behavior_state = EnemyBehaviorState.CHASING
        encounter["recovery"] = 0 if "recapture" in encounter["completed"] else 1
        if "resist" in encounter["completed"]:
            _move(game_state, enemy, hero, retreat=distance(hero, (enemy.column, enemy.row)) <= 2)
        return
    separation = distance(hero, (enemy.column, enemy.row))
    if separation > 4 or (separation > 2 and encounter["turn"] % 3 == 0):
        _move(game_state, enemy, hero)
    elif separation <= 1 and encounter["turn"] % 5 == 0:
        _move(game_state, enemy, hero, retreat=True)
    else:
        _prepare(game_state, enemy, hero)
