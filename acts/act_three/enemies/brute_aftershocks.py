from math import ceil

import pygame

from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType


ERUPTION_DURATION_MS = 720
AFTERSHOCK_DAMAGE_RATIO = 0.45


def warning_cells(floor):
    return {cell for shock in floor.act_three_brute_aftershocks if shock["phase"] == "warning"
            for cell in shock["cells"]}


def create_aftershock(game_state, enemy, cells, mode):
    if game_state.floor.presentation_act != 3 or enemy.type != "brute" or mode not in ("cleave", "iron_cleave", "iron_slam"):
        return
    cells = tuple(dict.fromkeys(cell for cell in cells if cell not in game_state.floor.trial_safe_cells))
    if not cells:
        return
    values, weights = enemy.damage_by_mode[mode]
    damage = max(1, ceil(sum(value * weight for value, weight in zip(values, weights))
                         / max(1, sum(weights)) * AFTERSHOCK_DAMAGE_RATIO))
    game_state.floor.act_three_brute_aftershocks.append({
        "cells": cells, "source": enemy.name, "origin": (enemy.column, enemy.row),
        "phase": "warning", "damage": damage, "created_at": pygame.time.get_ticks(), "erupted_at": -1,
    })
    game_state.emit(GameEvent(type=GameEventType.ENVIRONMENT, actor=enemy.name,
                              origin=(enemy.column, enemy.row), positions=cells,
                              data={"kind": "brute_aftershock_warning", "enemy_type": "brute", "mode": "brute_aftershock"}))
    add_log_message(game_state.combat_log, f"{enemy.name}'s fractured ground will erupt next turn.", category="warning")


def _hit(game_state, shocks, target, position, apply_damage):
    overlapping = [shock for shock in shocks if position in shock["cells"]]
    if not overlapping:
        return
    shock = max(overlapping, key=lambda item: item["damage"])
    damage = apply_damage(shock["damage"])
    game_state.emit(GameEvent(type=GameEventType.HIT, actor=shock["source"], target=target,
                              origin=shock["origin"], destination=position, amount=damage,
                              data={"kind": "brute_aftershock", "enemy_type": "brute"}))
    if target == "hero" and damage > 0:
        game_state.player.invisibility_turns = 0
        add_log_message(game_state.combat_log, f"The ruptured ground hits hero for {damage}.", category="enemy_attack")


def advance_aftershocks(game_state):
    from acts.act_three.abilities.greater_manifestation import damage_manifestation
    from acts.act_three.abilities.summoner import damage_summoner_familiar
    from systems.player_combat import damage_player

    floor, player = game_state.floor, game_state.player
    now = pygame.time.get_ticks()
    floor.act_three_brute_aftershocks[:] = [
        shock for shock in floor.act_three_brute_aftershocks
        if shock["phase"] == "warning" or now - shock["erupted_at"] < ERUPTION_DURATION_MS
    ]
    erupting = []
    for shock in floor.act_three_brute_aftershocks:
        if shock["phase"] != "warning":
            continue
        shock["phase"] = "erupting"
        shock["erupted_at"] = now
        erupting.append(shock)
        game_state.emit(GameEvent(type=GameEventType.ENVIRONMENT, actor=shock["source"],
                                  origin=shock["origin"], positions=shock["cells"],
                                  data={"kind": "brute_aftershock"}))
    if not erupting:
        return
    if player.health > 0:
        _hit(game_state, erupting, "hero", (floor.player_column, floor.player_row),
             lambda amount: damage_player(game_state, amount, damage_kind="physical"))
        if player.health <= 0:
            game_state.emit(GameEvent(type=GameEventType.DEATH, actor="hero",
                                      destination=(floor.player_column, floor.player_row),
                                      data={"cause": "brute aftershock"}))
            add_log_message(game_state.combat_log, "The hero has fallen.", category="death")
    if player.summoner_familiar_active and player.summoner_familiar_position is not None:
        _hit(game_state, erupting, "familiar", tuple(player.summoner_familiar_position),
             lambda amount: damage_summoner_familiar(game_state, amount))
    spirit = player.act_three.summoner_manifestation
    if spirit is not None and spirit["health"] > 0 and spirit["floor"] == game_state.floor_index:
        _hit(game_state, erupting, "greater_manifestation", tuple(spirit["position"]),
             lambda amount: damage_manifestation(game_state, amount, now))
