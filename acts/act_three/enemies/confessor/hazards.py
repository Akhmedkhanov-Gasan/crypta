import pygame

from acts.act_three.enemies.confessor.geometry import apply_map, cells, connected_cells, neighbors, route
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType


def schedule(game_state, kind):
    floor = game_state.floor
    encounter = floor.confessor_encounter
    available = cells(encounter) - {encounter["home"]}
    hero = floor.player_column, floor.player_row
    goals = set(neighbors(encounter["home"])) & available
    barriers = encounter["barriers"]
    available = connected_cells(available, hero, barriers)
    goals &= available
    protected = set(route(available, hero, goals, barriers)) | goals | {hero}
    entrance = {passage.trigger_position for passage in floor.passages}
    protected |= entrance
    candidates = sorted(available - protected)
    severity = encounter["severity"]
    if kind == "fractures":
        selected = set()
        ordered = sorted(candidates, key=lambda cell: (
            (cell[0] * 19 + cell[1] * 31 + encounter["turn"] * 7) % 17, cell))
        limit = max(9, round(len(available) * (0.24 + severity * 0.075)))
        for cell in ordered:
            remaining = available - selected - {cell}
            reached = connected_cells(remaining, hero, barriers)
            if reached == remaining and goals & reached:
                selected.add(cell)
            if len(selected) >= limit:
                break
    else:
        selected = {cell for cell in candidates
                    if (cell[0] * 23 + cell[1] * 13 + encounter["turn"] * 5) % 10 < min(9, 5 + severity * 2)}
    encounter["hazard_pending"] = {"kind": kind, "cells": selected, "at": pygame.time.get_ticks()}


def hurt(game_state, amount, kind):
    from systems.player_combat import damage_player

    dealt = damage_player(game_state, amount, "physical" if kind == "claws" else "shadow",
                          is_attack=kind != "darkness")
    floor = game_state.floor
    game_state.emit(GameEvent(type=GameEventType.HIT, actor="Confessor", target="hero",
                              destination=(floor.player_column, floor.player_row), amount=dealt,
                              data={"enemy_type": "confessor", "kind": kind}))
    add_log_message(game_state.combat_log, f"{kind.replace('_', ' ').capitalize()} deals {dealt} damage.", category="enemy_attack")
    if game_state.player.health <= 0:
        game_state.emit(GameEvent(type=GameEventType.DEATH, actor="hero",
                                  destination=(floor.player_column, floor.player_row), data={"cause": kind}))


def release_fractures(game_state):
    encounter = game_state.floor.confessor_encounter
    pending = encounter.pop("fracture_release", None)
    if pending is None:
        return
    hero = game_state.floor.player_column, game_state.floor.player_row
    encounter["fractures"] = pending - {hero}
    encounter["fracture_opened_at"] = pygame.time.get_ticks()
    encounter["cast_effect"] = {"at": pygame.time.get_ticks(), "kind": "fractures"}
    apply_map(game_state.floor)


def advance(game_state):
    encounter = game_state.floor.confessor_encounter
    if encounter is None or encounter["scene"] or encounter["phase"] not in ("combat", "capture"):
        return
    encounter["turn"] += 1
    pending = encounter["hazard_pending"]
    if pending:
        hero = game_state.floor.player_column, game_state.floor.player_row
        selected = pending["cells"] - {hero}
        encounter["hazard_pending"] = None
        if pending["kind"] == "fractures":
            from acts.act_three.enemies.confessor.scenes import begin

            encounter["fracture_release"] = selected
            begin(game_state, "chain_pull", pygame.time.get_ticks())
        else:
            encounter["darkness"] = selected
            encounter["cast_effect"] = {"at": pygame.time.get_ticks(), "kind": "obscure"}
            encounter["prisoner"] = "prisoner_obscure_idle"
            apply_map(game_state.floor)
    hero = game_state.floor.player_column, game_state.floor.player_row
    if hero in encounter["darkness"]:
        hurt(game_state, 4 + encounter["severity"] * 4, "darkness")
    encounter["storm"] = min(0.8, 0.18 + len(encounter["darkness"]) / 80)
