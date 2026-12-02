from acts.act_three.items.use import HEALING_ITEMS, consumable_area_cells
from game.events import GameEventType


def record_consumable_feedback(game_state, started_at):
    state = game_state.act_three
    floor = game_state.floor
    origin = floor.player_column, floor.player_row
    previous = state.consumable_feedback_events
    for event in game_state.events:
        if any(event is recorded for recorded in previous):
            continue
        kind = event.data.get("kind")
        position = event.destination if event.destination is not None else origin
        cells = (position,)
        if event.type is GameEventType.HEAL:
            if kind not in HEALING_ITEMS or event.target != "hero" or not event.amount:
                continue
        elif event.type is GameEventType.ATTACK and kind == "fire_bomb":
            kind = "fire_impact"
            position = tuple(event.data["target"])
            cells = event.positions
        elif event.type is GameEventType.ENVIRONMENT and kind == "spring_trap_trigger":
            kind = "spring_trap_closed"
        elif event.type is GameEventType.ENVIRONMENT and kind == "impulse_ignition":
            kind = event.data["item"]
            cells = event.positions
        elif event.type is GameEventType.ABILITY and kind == "consumable_used":
            kind = event.data["item"]
            if kind in ("spring_trap", "scroll_of_arcane_impulse") or (kind in HEALING_ITEMS and kind != "ironblood_tonic"):
                continue
            cells = consumable_area_cells(floor, kind, position)
            if kind == "ironblood_tonic":
                kind = "ironblood_guard"
        elif event.type is not GameEventType.ABILITY or kind not in ("ironblood_absorb", "stoneflesh_absorb"):
            continue
        state.consumable_effects.append({
            "kind": kind,
            "position": position,
            "origin": event.origin if event.origin is not None else origin,
            "cells": cells,
            "started_at": started_at,
            "floor": game_state.floor_index,
            "spark_target": event.data.get("spark_target"),
            "spark_ignites": event.data.get("spark_ignites", False),
        })
    state.consumable_feedback_events = tuple(game_state.events)
