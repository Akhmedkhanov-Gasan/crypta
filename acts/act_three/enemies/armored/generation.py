from math import ceil
import random

from acts.act_three.enemies.armored.balance import ARMORED_STATS, armored_config
from acts.act_three.enemies.balance import act_three_enemy_config
from acts.act_three.enemies.difficulty import revisit_depth
from game.state import EnemyBehaviorState


def configure_revisit(floor, index):
    revisit = floor.act_three_revisit
    if revisit is None or revisit.get("armored_population_version") == 1:
        return
    depth = revisit_depth(index)
    floor.combat_depth = depth
    candidates = [enemy for enemy in floor.enemies
                  if enemy.health > 0 and not enemy.is_summoned and enemy.type in ARMORED_STATS]
    rng = random.Random(floor.visual_seed ^ (depth * 7919))
    rng.shuffle(candidates)
    selected = []
    target = min(len(candidates), max(1, round(len(candidates) * 0.35))) if candidates else 0
    for enemy_type in ARMORED_STATS:
        enemy = next((enemy for enemy in candidates if enemy.type == enemy_type), None)
        if enemy is not None and len(selected) < target and sum(
            abs(enemy.column - other.column) + abs(enemy.row - other.row) <= 4 for other in selected
        ) < 2:
            selected.append(enemy)
    for enemy in candidates:
        if len(selected) >= target:
            break
        if enemy not in selected and sum(
            abs(enemy.column - other.column) + abs(enemy.row - other.row) <= 4 for other in selected
        ) < 2:
            selected.append(enemy)
    for enemy in floor.enemies:
        if enemy.health <= 0 or enemy.type not in (*ARMORED_STATS, "priest_ghost"):
            continue
        ratio = enemy.health / max(1, enemy.max_health)
        config = armored_config(enemy.type, depth) if enemy in selected else act_three_enemy_config(enemy.type, depth)
        enemy.max_health = config["max_health"]
        enemy.health = max(1, ceil(enemy.max_health * ratio))
        enemy.damage_by_mode = config["damage_by_mode"]
        enemy.aggro_radius = config["aggro_radius"]
        enemy.heal_amount = config.get("heal_amount", enemy.heal_amount)
        if enemy not in selected:
            continue
        enemy.is_armored = True
        enemy.max_armor = config["max_armor"]
        enemy.armor = enemy.max_armor
        enemy.experience_reward = config["experience_reward"]
        enemy.dodge_chance = 0.0
        enemy.shield_blocks_remaining = 0
        enemy.shield_durability = 0
        enemy.shield_cooldown_duration = 0
        if enemy.type == "sentinel":
            enemy.sentinel.shield_raised = False
            enemy.sentinel.shield_broken = True
        enemy.move_every = 1
        enemy.goblin_summon_used = True
        enemy.summon_windup_turns_remaining = 0
        enemy.summon_animation_started_at = -1
        enemy.attack_targets = []
        enemy.prepared_attack_mode = None
        enemy.attack_windup_turns_remaining = 0
        enemy.heal_target = None
        enemy.behavior_state = EnemyBehaviorState.CHASING if enemy.is_aggro else EnemyBehaviorState.IDLE
        enemy.name = f"Ironbound {enemy.name}"
    revisit["armored_population_version"] = 1
