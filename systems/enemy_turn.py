from acts.act_three.abilities.paladin_runes import effective_dodge_chance
import random

from acts.act_three.ai import (
    _familiar_is_preferred_target,
    _take_familiar_target_turn,
)
from acts.act_three.abilities.archer import (
    resolve_archer_barrage_zone_entry,
)
from acts.act_three.combat.stun import (
    finish_act_three_enemy_stun,
)
from acts.act_three.enemies.lantern_warden.settings import WARDEN_BLAST, WARDEN_BLAST_COOLDOWN, warden_is_charging
from acts.act_three.abilities.assassin import (
    resolve_assassin_shadow_reflex,
)
from acts.act_three.abilities.summoner import (
    damage_summoner_familiar,
    resolve_summoner_familiar_turn,
)
from acts.act_two.enemies.oracle.behavior import (
    ORACLE_LEGACY_COMBAT_ENABLED,
    update_oracle_projectiles,
)
from acts.act_two.enemies.oracle.combat import (
    take_oracle_combat_turn as take_oracle_turn,
)
from acts.act_two.enemies.oracle.health import (
    limit_oracle_phase_one_damage,
)
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from game.state import (
    EnemyBehaviorState,
    EnemyState,
    GameState,
)
from logic import (
    distance_between,
    get_enemy_occupied_positions,
    move_enemy_randomly,
    roll_enemy_damage,
    update_enemy_aggro,
    has_line_of_sight,
)
from acts.act_one.enemies.warden import (
    note_warden_attack_completed,
    resolve_warden_reposition,
    take_warden_turn,
)
from systems.enemy_ai.archer import take_archer_turn
from systems.enemy_ai.brute import take_brute_turn
from systems.enemy_ai.goblin import (
    goblin_should_join_combat,
    resolve_goblin_summon,
    take_goblin_turn,
)
from systems.enemy_ai.priest import (
    priest_should_join_combat,
    take_priest_turn,
    try_start_healing,
)
from systems.enemy_ai.sentinel import (
    apply_sentinel_knockback,
    take_sentinel_turn,
    try_raise_shield,
)
from systems.enemy_ai.standard import take_standard_turn
from systems.player_combat import (
    damage_player,
    resolve_enemy_defeat,
    try_block_enemy_attack,
)


def _attack_blocking_positions(floor):
    positions = {(chest.column, chest.row) for chest in floor.chests if not chest.is_open}
    positions.update((crate.column, crate.row) for crate in floor.breakable_crates if not crate.is_broken)
    positions.update(floor.trial_safe_cells)
    return positions


def _advance_enemy_bleed(game_state: GameState, enemy) -> bool:
    if enemy.bleed_turns <= 0 or enemy.bleed_damage <= 0:
        return False

    from acts.act_three.enemies.armored.armor import absorb_armor_damage

    damage = min(enemy.health, absorb_armor_damage(game_state, enemy, enemy.bleed_damage))
    damage = limit_oracle_phase_one_damage(
        enemy,
        damage,
    )
    enemy.health -= damage
    from acts.act_three.abilities.berserker_runes import record_rage_damage

    record_rage_damage(game_state.player, damage)
    enemy.bleed_turns -= 1
    game_state.emit(
        GameEvent(
            type=GameEventType.HIT,
            actor="bleed",
            target=enemy.name,
            destination=(enemy.column, enemy.row),
            amount=damage,
            data={
                "critical": False,
                "blocked": False,
                "player_class": game_state.player.player_class,
                "enemy_type": enemy.type,
                "kind": "bleed",
            },
        )
    )
    add_log_message(
        game_state.combat_log,
        f"{enemy.name} bleeds for {damage} damage.",
        category="debuff",
    )

    if (
        enemy.type in ("warden", "oracle")
        and (
            enemy.type != "oracle"
            or ORACLE_LEGACY_COMBAT_ENABLED
        )
        and enemy.health > 0
        and enemy.health <= enemy.max_health // 2
        and not enemy.second_phase_announced
    ):
        enemy.second_phase_announced = True
        if enemy.type == "oracle":
            enemy.phase_transition_pending = True
        add_log_message(
            game_state.combat_log,
            f"{enemy.name} enters phase two!",
            category="warning",
        )

    if enemy.health > 0:
        return False
    if enemy.type == "the_penitent_blade":
        from acts.act_three.enemies.penitent_blade.encounter import intercept_defeat

        if intercept_defeat(game_state, enemy):
            return True

    enemy.behavior_state = EnemyBehaviorState.DEAD
    game_state.emit(
        GameEvent(
            type=GameEventType.DEATH,
            actor=enemy.name,
            destination=(enemy.column, enemy.row),
            data={"enemy_type": enemy.type, "cause": "bleed"},
        )
    )
    add_log_message(
        game_state.combat_log,
        f"{enemy.name} bleeds out.",
        category="death",
    )
    resolve_enemy_defeat(game_state, enemy)
    return True

def _apply_sentinel_counter_knockback(
    game_state: GameState,
    sentinel: EnemyState,
) -> None:
    floor = game_state.floor
    origin = (
        floor.player_column,
        floor.player_row,
    )
    destination, collided = (
        sentinel_counter_knockback_destination(
            game_state,
            sentinel,
        )
    )

    if destination != origin:
        floor.player_column = destination[0]
        floor.player_row = destination[1]

        game_state.emit(
            GameEvent(
                type=GameEventType.MOVE,
                actor="hero",
                origin=origin,
                destination=destination,
                data={
                    "kind": "sentinel_shield_knockback",
                },
            )
        )

        add_log_message(
            game_state.combat_log,
            (
                f"{sentinel.name} knocks the hero "
                f"to {destination}."
            ),
            category="enemy_attack",
        )

    if not collided:
        return

    collision_damage = damage_player(
        game_state,
        1,
        damage_kind="physical",
        is_attack=True,
    )

    game_state.emit(
        GameEvent(
            type=GameEventType.HIT,
            actor=sentinel.name,
            target="hero",
            origin=(
                sentinel.column,
                sentinel.row,
            ),
            destination=destination,
            amount=collision_damage,
            data={
                "mode": "shield_collision",
                "enemy_type": sentinel.type,
            },
        )
    )

    add_log_message(
        game_state.combat_log,
        (
            f"The hero crashes into an obstacle "
            f"for {collision_damage} damage."
        ),
        category="enemy_attack",
    )


def resolve_enemy_turn(
    game_state: GameState,
    player_position_before_action: tuple[int, int],
    rogue_ability_activated: bool,
    hazard_costs: dict[tuple[int, int], int] | None = None,
    goblin_summoning_enabled: bool = False,
    enemy_turn_handlers=None,
    selected_enemy_id: int | None = None,
    run_prelude: bool = True,
    run_postlude: bool = True,
    initial_damaged_enemy_names: frozenset[str] | None = None,
) -> None:
    if hazard_costs is None:
        hazard_costs = {}
    from acts.act_three.trials.safety import player_is_safe, maintain_safety

    maintain_safety(game_state)
    player_in_trial = player_is_safe(game_state.floor)
    if run_prelude:
        from acts.act_three.enemies.armored.seals import advance_seals

        advance_seals(game_state.floor, tick=True)
        update_oracle_projectiles(game_state)
        resolve_summoner_familiar_turn(game_state)

    if run_prelude and game_state.player.health <= 0:
        game_state.emit(
            GameEvent(
                type=GameEventType.DEATH,
                actor="hero",
                destination=(
                    game_state.floor.player_column,
                    game_state.floor.player_row,
                ),
                data={"cause": "projectile"},
            )
        )
        (
            game_state.floor["player_column"],
            game_state.floor["player_row"],
        ) = player_position_before_action
        add_log_message(
            game_state.combat_log,
            "The hero has fallen.",
            category="death",
        )
    damaged_enemy_names = (
        initial_damaged_enemy_names
        if initial_damaged_enemy_names is not None
        else {
            event.target
            for event in game_state.events
            if (
                event.type is GameEventType.HIT
                and event.target is not None
                and event.amount is not None
                and event.amount > 0
            )
        }
    )
    for enemy in tuple(game_state.floor.enemies):
        if (
            selected_enemy_id is not None
            and id(enemy) != selected_enemy_id
        ):
            continue
        if game_state.player.health <= 0:
            break
        if enemy["health"] <= 0:
            enemy.behavior_state = EnemyBehaviorState.DEAD
            continue
        if enemy.type == "confessor":
            from acts.act_three.enemies.confessor.behavior import take_turn

            if not _advance_enemy_bleed(game_state, enemy):
                take_turn(game_state, enemy)
            continue
        if enemy.type == "the_penitent_blade":
            from acts.act_three.enemies.penitent_blade.encounter import can_fight

            if not can_fight(game_state.floor, enemy):
                continue
        if not enemy["is_active"]:
            enemy.behavior_state = EnemyBehaviorState.INACTIVE
            continue

        if (
                enemy.behavior_state
                is EnemyBehaviorState.PREPARING_SUMMON
                and enemy.name in damaged_enemy_names
        ):
            enemy.behavior_state = EnemyBehaviorState.CHASING
            enemy.summon_windup_turns_remaining = 0
            enemy.summon_animation_started_at = -1

            add_log_message(
                game_state.combat_log,
                f"{enemy.name}'s summoning ritual is interrupted.",
                category="player_attack",
            )
            continue

        if _advance_enemy_bleed(game_state, enemy):
            continue
        if enemy.type == "the_penitent_blade":
            from acts.act_three.enemies.penitent_blade.behavior import advance_pressure_turn

            if advance_pressure_turn(game_state, enemy):
                continue
        if enemy.possessed_by_summoner:
            continue
        lantern_charging = warden_is_charging(enemy)
        if enemy.type == "lantern_warden" and enemy.lantern_warden_blast_cooldown > 0:
            enemy.lantern_warden_blast_cooldown -= 1
        if (
            enemy.type == "sentinel"
            and enemy.sentinel.recovery_turns > 0
        ):
            enemy.sentinel.recovery_turns -= 1
            enemy.madness_turns = max(0, enemy.madness_turns - 1)
            continue
        if enemy.stun_turns > 0 and not lantern_charging:
            enemy.stun_turns -= 1
            enemy.madness_turns = max(0, enemy.madness_turns - 1)
            enemy.attack_targets = []
            enemy.prepared_attack_mode = None
            enemy.attack_windup_turns_remaining = 0
            enemy.heal_target = None
            if (
                enemy.stun_turns == 0
                and game_state.floor.presentation_act != 3
            ):
                add_log_message(
                    game_state.combat_log,
                    f"{enemy.name} recovers from the stun.",
                    category="buff",
                )
            continue

        if (
            game_state.floor.presentation_act == 3
            and finish_act_three_enemy_stun(game_state, enemy)
        ):
            add_log_message(
                game_state.combat_log,
                f"{enemy.name} recovers from the stun.",
                category="buff",
            )

        if enemy.madness_turns > 0 and not player_in_trial and not lantern_charging:
            from acts.act_three.abilities.warlock_madness import take_madness_turn

            take_madness_turn(game_state, enemy)
            continue
        if (
            game_state.player.invisibility_turns > 0
            and enemy.type != "the_penitent_blade"
            and not lantern_charging
        ):
            if (
                game_state.player.selected_rune_id == "rune_of_the_veil"
                and enemy.type in ("warden", "oracle")
            ):
                continue

            enemy["is_aggro"] = False
            enemy.behavior_state = EnemyBehaviorState.IDLE
            enemy["attack_targets"] = []
            enemy["prepared_attack_mode"] = None
            enemy.attack_windup_turns_remaining = 0
            enemy["heal_target"] = None
            continue
        if enemy.skip_next_movement and not lantern_charging:
            enemy.skip_next_movement = False
            enemy.attack_targets = []
            enemy.prepared_attack_mode = None
            enemy.attack_windup_turns_remaining = 0
            enemy.heal_target = None
            continue
        if enemy.binding_turns > 0 and not lantern_charging:
            enemy.binding_turns -= 1
            enemy.attack_targets = []
            enemy.prepared_attack_mode = None
            enemy.attack_windup_turns_remaining = 0
            if enemy.binding_turns == 0:
                add_log_message(
                    game_state.combat_log,
                    f"{enemy.name} breaks free of the binding.",
                    category="buff",
                )
            continue

        if player_in_trial:
            from acts.act_three.trials.safety import idle_turn

            idle_turn(game_state, enemy, hazard_costs)
            continue
        if (
            enemy.type == "warden"
            and resolve_warden_reposition(game_state, enemy)
        ):
            continue
        if (
                enemy.behavior_state
                is EnemyBehaviorState.PREPARING_SUMMON
        ):
            if not goblin_summoning_enabled:
                enemy.behavior_state = EnemyBehaviorState.CHASING
                enemy.summon_windup_turns_remaining = 0
                enemy.summon_animation_started_at = -1
                continue

            if game_state.floor.presentation_act == 3:
                from acts.act_three.enemies.goblin.summoning import advance_goblin_summon

                advance_goblin_summon(game_state, enemy, hazard_costs)
                continue

            if enemy.summon_windup_turns_remaining > 0:
                enemy.summon_windup_turns_remaining -= 1
                continue

            resolve_goblin_summon(
                game_state,
                enemy,
                hazard_costs,
            )
            continue
        if game_state.floor.presentation_act == 3:
            from acts.act_three.enemies.armored.behavior import resolve_armored_preparation

            if resolve_armored_preparation(game_state, enemy):
                continue
        if (
            enemy.behavior_state
            is EnemyBehaviorState.PREPARING_ATTACK
        ):
            if enemy.attack_windup_turns_remaining > 0:
                enemy.attack_windup_turns_remaining -= 1
                continue

            attack_targets = enemy["attack_targets"]
            attack_mode = enemy["prepared_attack_mode"]
            if enemy.type == "lantern_warden" and attack_mode == WARDEN_BLAST:
                enemy.lantern_warden_blast_count += 1
                enemy.lantern_warden_blast_cooldown = WARDEN_BLAST_COOLDOWN + 1
            damage_targets = attack_targets
            if enemy.type == "the_penitent_blade":
                from acts.act_three.enemies.penitent_blade.behavior import real_attack_cells, record_strike

                damage_targets = real_attack_cells(game_state.floor, attack_mode, attack_targets)
                record_strike(game_state, enemy, attack_mode, attack_targets)
            if enemy.type == "sentinel" and attack_mode == "shield_bash":
                enemy.sentinel.recovery_turns = 1
            if game_state.floor.presentation_act == 3 and enemy.type == "mimic":
                from acts.act_three.enemies.mimic.settings import HEAVY_ATTACKS

                if attack_mode in HEAVY_ATTACKS:
                    enemy.skip_next_movement = True
            enemy["attack_targets"] = []
            enemy["prepared_attack_mode"] = None
            enemy.attack_windup_turns_remaining = 0
            enemy.behavior_state = EnemyBehaviorState.CHASING
            game_state.emit(
                GameEvent(
                    type=GameEventType.ATTACK,
                    actor=enemy.name,
                    origin=(enemy.column, enemy.row),
                    positions=tuple(attack_targets),
                    data={
                        "mode": attack_mode,
                        "enemy_type": enemy.type,
                    },
                )
            )

            if game_state.floor.presentation_act == 3 and enemy.type == "brute":
                from acts.act_three.enemies.brute.aftershocks import create_aftershock

                create_aftershock(game_state, enemy, attack_targets, attack_mode)
            if enemy.type == "lantern_warden" and enemy.prepared_attack_target == "hero":
                from acts.act_three.combat.lantern_summon_hits import resolve_lantern_summon_hits
                from acts.act_three.enemies.lantern_warden.soulfire import ignite_soulfire

                ignite_soulfire(game_state.floor, enemy, attack_targets, attack_mode)
                resolve_lantern_summon_hits(game_state, enemy, attack_targets, attack_mode)

            if enemy.prepared_attack_target == "greater_manifestation":
                from acts.act_three.abilities.greater_manifestation import damage_manifestation

                enemy.prepared_attack_target = "hero"
                spirit = game_state.player.act_three.summoner_manifestation
                if spirit is not None and spirit["health"] > 0 and tuple(spirit["position"]) in attack_targets:
                    damage = damage_manifestation(game_state, roll_enemy_damage(enemy, attack_mode), game_state.player.familiar_turn_started_at, attacker=enemy.name)
                    game_state.emit(GameEvent(type=GameEventType.HIT, actor=enemy.name, target="greater_manifestation",
                                              origin=(enemy.column, enemy.row), destination=spirit["position"], amount=damage,
                                              data={"mode": attack_mode}))
                continue

            if enemy.prepared_attack_target == "familiar":
                enemy.prepared_attack_target = "hero"
                familiar_position = (
                    game_state.player.summoner_familiar_position
                )
                if (
                    familiar_position is not None
                    and game_state.player.summoner_familiar_active
                    and familiar_position in attack_targets
                ):
                    damage = roll_enemy_damage(
                        enemy,
                        attack_mode,
                    )
                    damage = damage_summoner_familiar(
                        game_state,
                        damage,
                    )
                    game_state.emit(
                        GameEvent(
                            type=GameEventType.HIT,
                            actor=enemy.name,
                            target="familiar",
                            origin=(enemy.column, enemy.row),
                            destination=familiar_position,
                            amount=damage,
                            data={"mode": attack_mode},
                        )
                    )
                    add_log_message(
                        game_state.combat_log,
                        (
                            f"{enemy.name} hits the familiar "
                            f"for {damage}."
                        ),
                        category="enemy_attack",
                    )
                else:
                    add_log_message(
                        game_state.combat_log,
                        f"{enemy.name} misses the familiar.",
                        category="defense",
                    )
                continue

            if (
                game_state.floor["player_column"],
                game_state.floor["player_row"],
            ) in damage_targets:
                is_lethal_oracle_shockwave = (
                    enemy["type"] == "oracle"
                    and attack_mode == "shockwave"
                )
                is_lantern_rupture = enemy.type == "lantern_warden" and attack_mode == WARDEN_BLAST
                lethal_attack = is_lethal_oracle_shockwave or is_lantern_rupture
                damage_kind = "physical"
                if is_lantern_rupture:
                    damage_kind = "lethal"
                elif enemy.type in ("priest", "priest_ghost", "oracle") and attack_mode != "melee":
                    damage_kind = "magic"

                if (
                    not lethal_attack
                    and random.random()
                    < effective_dodge_chance(game_state.player)
                ):
                    game_state.emit(
                        GameEvent(
                            type=GameEventType.DODGE,
                            actor=enemy.name,
                            target="hero",
                            origin=(enemy.column, enemy.row),
                            destination=(
                                game_state.floor.player_column,
                                game_state.floor.player_row,
                            ),
                            data={"mode": attack_mode},
                        )
                    )
                    add_log_message(
                        game_state.combat_log,
                        (
                            f"Hero dodges "
                            f"{enemy['name']}'s attack."
                        ),
                        category="defense",
                    )
                    resolve_assassin_shadow_reflex(
                        game_state,
                        enemy,
                    )
                elif (
                            not lethal_attack
                            and try_block_enemy_attack(
                        game_state,
                        enemy.name,
                        (enemy.column, enemy.row),
                    )
                    ):
                    pass
                else:
                    damage = (
                        game_state.player.health
                        if lethal_attack
                        else roll_enemy_damage(
                            enemy,
                            attack_mode,
                        )
                    )
                    damage = damage_player(
                        game_state,
                        damage,
                        is_attack=not is_lantern_rupture,
                        damage_kind=damage_kind,
                    )
                    if game_state.player.invisibility_turns > 0:
                        game_state.player.invisibility_turns = 0
                        add_log_message(
                            game_state.combat_log,
                            "The rogue becomes visible after taking damage.",
                            category="debuff",
                        )
                    game_state.emit(
                        GameEvent(
                            type=GameEventType.HIT,
                            actor=enemy.name,
                            target="hero",
                            origin=(enemy.column, enemy.row),
                            destination=(
                                game_state.floor.player_column,
                                game_state.floor.player_row,
                            ),
                            amount=damage,
                            data={"mode": attack_mode},
                        )
                    )
                    add_log_message(
                        game_state.combat_log,
                        (
                            f"{enemy['name']} hits hero "
                            f"for {damage}."
                        ),
                        category="enemy_attack",
                    )
                    if (
                        attack_mode == "shield_bash"
                        and game_state.player.health > 0
                    ):
                        apply_sentinel_knockback(game_state, enemy)
            else:
                add_log_message(
                    game_state.combat_log,
                    f"{enemy['name']} misses.",
                    category="defense",
                )

            if game_state.player.health <= 0:
                game_state.emit(
                    GameEvent(
                        type=GameEventType.DEATH,
                        actor="hero",
                        destination=(
                            game_state.floor.player_column,
                            game_state.floor.player_row,
                        ),
                        data={"cause": enemy.name},
                    )
                )
                if attack_mode != "shield_bash":
                    (
                        game_state.floor["player_column"],
                        game_state.floor["player_row"],
                    ) = player_position_before_action
                add_log_message(
                    game_state.combat_log,
                    "The hero has fallen.",
                    category="death",
                )
                break

            if enemy.type == "warden":
                note_warden_attack_completed(
                    game_state,
                    enemy,
                )
            elif enemy.type == "the_penitent_blade":
                from acts.act_three.enemies.penitent_blade.behavior import continue_pressure_attack

                continue_pressure_attack(game_state, enemy, attack_mode, _attack_blocking_positions(game_state.floor))

            continue

        if (
            enemy.behavior_state
            is EnemyBehaviorState.PREPARING_HEAL
            and enemy["heal_target"] is not None
        ):
            heal_target = enemy["heal_target"]
            enemy["heal_target"] = None
            enemy.behavior_state = EnemyBehaviorState.CHASING

            if (
                heal_target.health > 0
                and heal_target.curse_turns > 0
            ):
                enemy.heal_cooldown = (
                    enemy.heal_cooldown_duration
                )
                add_log_message(
                    game_state.combat_log,
                    (
                        f"The curse prevents healing "
                        f"{heal_target.name}."
                    ),
                    category="debuff",
                )
                continue

            if (
                    heal_target.health > 0
                    and heal_target.health < heal_target.max_health
                    and distance_between(
                enemy.column,
                enemy.row,
                heal_target.column,
                heal_target.row,
            )
                    <= enemy.heal_range
                    and has_line_of_sight(
                game_state.floor.map,
                enemy.column,
                enemy.row,
                heal_target.column,
                heal_target.row,
            )
            ):
                previous_health = heal_target["health"]
                heal_target["health"] = min(
                    heal_target["max_health"],
                    heal_target["health"]
                    + enemy["heal_amount"],
                )
                healed_amount = (
                    heal_target["health"]
                    - previous_health
                )
                game_state.emit(
                    GameEvent(
                        type=GameEventType.HEAL,
                        actor=enemy.name,
                        target=heal_target.name,
                        origin=(enemy.column, enemy.row),
                        destination=(
                            heal_target.column,
                            heal_target.row,
                        ),
                        amount=healed_amount,
                        data={"enemy_type": enemy.type},
                    )
                )
                enemy["heal_cooldown"] = (
                    enemy[
                        "heal_cooldown_duration"
                    ]
                )
                add_log_message(
                    game_state.combat_log,
                    (
                        f"{enemy['name']} heals "
                        f"{heal_target['name']} "
                        f"for {healed_amount}."
                    ),
                    category="enemy_healing",
                )
                continue

        enemy_was_aggro = enemy.is_aggro

        update_enemy_aggro(
            game_state.floor.map,
            enemy,
            game_state.floor.player_column,
            game_state.floor.player_row,
        )

        priest_joined_to_support = (
                enemy.type == "priest"
                and not enemy.is_aggro
                and priest_should_join_combat(
                    enemy,
                    game_state.floor.enemies,
                )
        )

        goblin_joined_to_support = (
            enemy.type == "goblin"
            and not enemy.is_aggro
            and goblin_should_join_combat(
                game_state,
                enemy,
            )
        )

        if (
            priest_joined_to_support
            or goblin_joined_to_support
        ):
            enemy.is_aggro = True

        if not enemy_was_aggro and enemy.is_aggro:
            enemy.behavior_state = EnemyBehaviorState.CHASING

            if priest_joined_to_support:
                message = (
                    f"{enemy.name} joins the fight "
                    "to support its allies."
                )
            elif goblin_joined_to_support:
                message = (
                    f"{enemy.name} answers "
                    "the pack's battle cry."
                )
            else:
                message = f"{enemy.name} spots the hero."

            add_log_message(
                game_state.combat_log,
                message,
                category="warning",
            )

        occupied_positions = {
            position
            for other_enemy in game_state.floor["enemies"]
            if (
                other_enemy is not enemy
                and other_enemy["health"] > 0
            )
            for position
            in get_enemy_occupied_positions(
                other_enemy
            )
        }
        occupied_positions.update(
            (chest["column"], chest["row"])
            for chest in game_state.floor["chests"]
            if not chest["is_open"]
        )
        from acts.act_three.trials.safety import blocked_anchors

        occupied_positions.update(blocked_anchors(game_state.floor, enemy))
        occupied_positions.update(
            (crate.column, crate.row)
            for crate in game_state.floor.breakable_crates
            if not crate.is_broken
        )
        occupied_positions.add(
            (
                game_state.floor["stairs_column"],
                game_state.floor["stairs_row"],
            )
        )
        occupied_positions.add(
            (
                game_state.floor.player_column,
                game_state.floor.player_row,
            )
        )
        if (
            game_state.player.summoner_familiar_active
            and game_state.player.summoner_familiar_position
            is not None
        ):
            occupied_positions.add(
                game_state.player.summoner_familiar_position
            )
        spirit = game_state.player.act_three.summoner_manifestation
        if spirit is not None and spirit["health"] > 0 and spirit["floor"] == game_state.floor_index:
            occupied_positions.add(tuple(spirit["position"]))
        attack_blocking_positions = _attack_blocking_positions(game_state.floor)
        if game_state.floor.presentation_act == 3:
            from acts.act_three.enemies.armored.behavior import take_armored_turn

            if take_armored_turn(game_state, enemy, occupied_positions, attack_blocking_positions, hazard_costs):
                continue
        turn_handler = (
            enemy_turn_handlers.get(enemy.type)
            if enemy_turn_handlers is not None
            else None
        )

        if turn_handler is not None:
            turn_handler(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                hazard_costs,
            )
            continue
        if _familiar_is_preferred_target(game_state, enemy):
            enemy.is_aggro = True
            enemy.behavior_state = EnemyBehaviorState.CHASING
            _take_familiar_target_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
            )
            continue

        if not enemy["is_aggro"]:
            enemy.behavior_state = EnemyBehaviorState.IDLE
            previous_position = (enemy.column, enemy.row)
            (
                enemy["column"],
                enemy["row"],
            ) = move_enemy_randomly(
                game_state.floor.map,
                enemy,
                game_state.floor.player_column,
                game_state.floor.player_row,
                occupied_positions,
                game_state.floor.barriers,
                hazard_costs,
            )
            if enemy.movement_bounds is not None:
                left, top, right, bottom = enemy.movement_bounds
                if not (
                    left <= enemy.column <= right
                    and top <= enemy.row <= bottom
                ):
                    enemy.column, enemy.row = previous_position
            new_position = (enemy.column, enemy.row)

            if new_position != previous_position:
                game_state.emit(
                    GameEvent(
                        type=GameEventType.MOVE,
                        actor=enemy.name,
                        origin=previous_position,
                        destination=new_position,
                        data={"kind": "wander"},
                    )
                )
                resolve_archer_barrage_zone_entry(
                    game_state,
                    enemy,
                    previous_position,
                )
                if enemy.health <= 0:
                    continue
            enemy_was_aggro = enemy["is_aggro"]
            update_enemy_aggro(
                game_state.floor["map"],
                enemy,
                game_state.floor["player_column"],
                game_state.floor["player_row"],
            )

            if (
                not enemy_was_aggro
                and enemy["is_aggro"]
            ):
                enemy.behavior_state = (
                    EnemyBehaviorState.CHASING
                )
                add_log_message(
                    game_state.combat_log,
                    f"{enemy['name']} spots the hero.",
                    category="warning",
                )

        if (
            enemy.behavior_state
            is not EnemyBehaviorState.CHASING
        ):
            continue

        shield_is_ready = (
                enemy.shield_blocks_remaining == 0
                and enemy.shield_cooldown == 0
        )
        heal_is_ready = enemy.heal_cooldown == 0

        if enemy.shield_cooldown > 0:
            enemy.shield_cooldown -= 1

        if enemy.heal_cooldown > 0:
            enemy.heal_cooldown -= 1

        distance_to_player = distance_between(
            enemy.column,
            enemy.row,
            game_state.floor.player_column,
            game_state.floor.player_row,
        )

        if enemy.type == "oracle":
            take_oracle_turn(
                game_state,
                enemy,
            )
            continue

        if (
            enemy.type == "sentinel"
            and try_raise_shield(
                game_state,
                enemy,
                shield_is_ready,
                distance_to_player,
            )
        ):
            continue

        if (
            enemy.type == "priest"
            and try_start_healing(
                game_state,
                enemy,
                occupied_positions,
                heal_is_ready,
            )
        ):
            continue

        if enemy.type == "sentinel":
            take_sentinel_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                hazard_costs,
            )
        elif enemy.type == "warden":
            take_warden_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
            )
        elif enemy.type == "archer":
            take_archer_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                distance_to_player,
                hazard_costs,
            )
        elif enemy.type == "brute":
            take_brute_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                hazard_costs,
            )
        elif enemy.type == "priest":
            take_priest_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                hazard_costs,
            )
        elif enemy.type == "goblin":
            take_goblin_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                hazard_costs,
                summoning_enabled=goblin_summoning_enabled,
            )
        else:
            take_standard_turn(
                game_state,
                enemy,
                occupied_positions,
                attack_blocking_positions,
                hazard_costs,
            )

    if run_postlude:
        if (
            game_state.player.invisibility_turns > 0
            and not rogue_ability_activated
            and not game_state.player.veil_triggered_this_turn
        ):
            game_state.player.invisibility_turns -= 1

            if game_state.player.invisibility_turns == 0:
                add_log_message(
                    game_state.combat_log,
                    "The rogue becomes visible.",
                    category="ability",
                )

        game_state.player.veil_triggered_this_turn = False
