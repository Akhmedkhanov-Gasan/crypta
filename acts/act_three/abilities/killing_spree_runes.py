import random

from acts.act_three.abilities.spree_targets import plan_spree, spree_targets
from acts.act_three.rune_master.definitions import (
    CARNAGE_EXTRA_ATTACKS, EXECUTIONER_DAMAGE_MULTIPLIER,
    has_ability_rune,
)
from acts.act_three.settings import (
    ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER,
    ASSASSIN_ULTIMATE_PRELUDE_MS,
    ASSASSIN_ULTIMATE_STEP_MS,
)
from game.events import GameEventType
from systems.player_combat import attack_enemy, resolve_enemy_defeat


def _redirect_remaining(game_state, index, extra=0):
    player = game_state.player
    remaining = len(player.ultimate_targets) - index + extra
    history = player.ultimate_targets[:index]
    player.ultimate_targets[index:] = plan_spree(spree_targets(game_state), remaining, history)
    del player.ultimate_visual_variants[index:]
    previous = player.ultimate_visual_variants[-1] if player.ultimate_visual_variants else None
    for _ in player.ultimate_targets[index:]:
        previous = random.choice([value for value in range(4) if value != previous])
        player.ultimate_visual_variants.append(previous)
    return index < len(player.ultimate_targets)


def advance_killing_spree(game_state, oracle_hit_reaction, current_time, *, finish=False):
    player = game_state.player
    carnage = has_ability_rune(player, "rune_of_carnage")
    executioner = has_ability_rune(player, "rune_of_the_executioner")
    elapsed = current_time - player.ultimate_animation_started_at - ASSASSIN_ULTIMATE_PRELUDE_MS
    while player.ultimate_resolved_strikes < len(player.ultimate_targets):
        index = player.ultimate_resolved_strikes
        name = player.ultimate_targets[index]
        enemy = next((enemy for enemy in game_state.floor.enemies if enemy.name == name and enemy.health > 0), None)
        if enemy is None:
            if executioner:
                del player.ultimate_targets[index:]
                del player.ultimate_visual_variants[index:]
                break
            if not _redirect_remaining(game_state, index):
                break
            continue
        if not finish and elapsed < (index + 0.72) * ASSASSIN_ULTIMATE_STEP_MS:
            break
        player.ultimate_resolved_strikes += 1
        multiplier = ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER
        if executioner:
            multiplier *= EXECUTIONER_DAMAGE_MULTIPLIER
        event_start = len(game_state.events)
        defeated = attack_enemy(
            game_state, enemy, player.damage_min, player.damage_max, player.crit_chance,
            attacker_position=player.ultimate_origin,
            damage_multiplier=multiplier, grant_ability_charge=False,
        )
        result = next((
            event for event in reversed(game_state.events[event_start:])
            if event.actor == "hero" and event.target == name
            and event.type in (GameEventType.HIT, GameEventType.DODGE)
        ), None)
        hit = result is not None and result.type is GameEventType.HIT
        blocked = hit and result.data.get("blocked", False)
        player.ultimate_strike_feedback.append({
            "position": (enemy.column, enemy.row),
            "started_at": current_time,
            "damage": (result.amount or 0) if hit else 0,
            "critical": hit and result.data.get("critical", False),
            "outcome": "block" if blocked else "hit" if hit else "miss",
            "style": "executioner" if executioner else "carnage" if carnage else "normal",
            "index": index,
        })
        if hit and not blocked:
            player.ultimate_impact_positions.append((enemy.column, enemy.row))
            player.ultimate_impact_started_at = current_time
        if enemy.type == "oracle":
            oracle_hit_reaction(enemy, game_state.floor, game_state.combat_log)
        if not defeated:
            continue
        resolve_enemy_defeat(game_state, enemy)
        if enemy.death_animation_started_at < 0:
            enemy.death_animation_started_at = current_time
        if executioner:
            del player.ultimate_targets[index + 1:]
            del player.ultimate_visual_variants[index + 1:]
            continue
        extra = 0
        if carnage and not player.ultimate_bonus_strikes_awarded:
            extra = CARNAGE_EXTRA_ATTACKS
            player.ultimate_bonus_strikes_awarded = True
        _redirect_remaining(game_state, index + 1, extra)
