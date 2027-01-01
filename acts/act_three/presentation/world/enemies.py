import pygame

from acts.act_three.enemies.catalog import LANTERN_WARDEN_TYPE
from acts.act_three.presentation.enemies.lantern_warden import (
    draw_lantern_warden,
)
from acts.act_three.presentation.enemies.priest_ghost import (
    draw_priest_ghost_attack_effects,
    draw_priest_ghost_rebirth_effect,
)
from acts.act_three.presentation.enemies.goblin_summoning import (
    draw_goblin_summoning,
    emerging_goblin_sprite,
)
from acts.act_three.presentation.stun_effect import (
    draw_act_three_enemy_stun,
)
from acts.act_three.presentation.items.binding_chains import draw_binding_chains
from logic import get_enemy_occupied_positions
from acts.act_three.presentation.actors import (
    _draw_enemy_movement_effects,
    _enemy_sprite,
    _enemy_world_position,
)
from acts.act_three.presentation.warlock import (
    draw_warlock_curse_status,
)
from acts.act_three.presentation.animation import _stable_text_seed
from acts.act_three.presentation.combat_effects import (
    _draw_enemy_hit_feedback,
    _enemy_hit_feedback_active,
    _enemy_hit_offset,
)
from acts.act_three.presentation.lighting import draw_actor_shadow
from acts.act_three.presentation.enemies.combat_visibility import register_enemy_overlay
from acts.act_three.presentation.enemies.armored_presence import draw_armored_presence
from acts.act_three.presentation.enemies.mimic import draw_mimic_world_effects
from acts.act_three.presentation.status_effects import (
    _draw_healing_aura,
    _draw_warlock_curse_aura,
)
from acts.act_three.presentation.view import _view_position
from acts.act_three.presentation.enemies.sentinel import (
    draw_sentinel_status,
)
from game.state import EnemyBehaviorState
from presentation.layout import ACT_THREE_TILE_SIZE
from settings import DANGER_BORDER_COLOR


def draw_world_enemies(
    context,
    game_state,
    fonts,
    assets,
    current_time,
):
    floor = context.floor
    from acts.act_three.presentation.bosses.confessor.renderer import draw_actors

    draw_actors(context, assets, current_time)
    from acts.act_three.presentation.enemies.lantern_warden.encounter import draw_sleeping_warden, draw_ability_impacts

    draw_ability_impacts(context, current_time)
    draw_sleeping_warden(context, assets, current_time)
    draw_mimic_world_effects(context, current_time)
    stun_visuals = game_state.act_three.enemy_stun_visuals
    consumed_corpses = (
        game_state.act_three.priest_rebirth_consumed_corpses
    )
    current_enemy_ids = {
        id(enemy)
        for enemy in floor.enemies
    }
    consumed_corpses.intersection_update(
        current_enemy_ids
    )
    living_enemy_ids = {
        id(enemy)
        for enemy in floor.enemies
        if enemy.health > 0
    }
    for enemy_id in tuple(stun_visuals):
        if enemy_id not in living_enemy_ids:
            del stun_visuals[enemy_id]
    visible_enemies = [
        enemy
        for enemy in floor.enemies
        if (
            enemy.type != "confessor"
            and id(enemy) not in consumed_corpses
            and get_enemy_occupied_positions(enemy)
            & floor.visible_cells
        )
    ]
    living_enemies = [
        enemy
        for enemy in visible_enemies
        if enemy.health > 0
    ]
    rendered_enemies = [
        enemy
        for enemy in visible_enemies
        if (
            enemy.health > 0
            or enemy.type == LANTERN_WARDEN_TYPE
            or enemy.type in ("mimic", "the_penitent_blade")
            or (
                enemy.type
                in (
                    "archer",
                    "brute",
                    "goblin",
                    "priest",
                    "priest_ghost",
                    "sentinel",
                )
                and enemy.behavior_state
                is EnemyBehaviorState.DEAD
            )
            or _enemy_hit_feedback_active(
                enemy,
                current_time,
            )
        )
    ]
    healing_aura_seeds = {}

    for enemy in living_enemies:
        heal_target = enemy.heal_target

        if (
            enemy.type == "priest"
            and enemy.behavior_state
            is EnemyBehaviorState.PREPARING_HEAL
            and heal_target is not None
            and heal_target.health > 0
        ):
            link_seed = (
                floor.visual_seed
                ^ _stable_text_seed(
                    f"heal:{enemy.name}:{heal_target.name}"
                )
            )
            healing_aura_seeds[id(enemy)] = link_seed
            healing_aura_seeds[id(heal_target)] = (
                link_seed ^ 0x9E3779B9
            )

    for enemy in living_enemies:
        aura_seed = healing_aura_seeds.get(id(enemy))

        if aura_seed is None:
            continue

        aura_position = _view_position(
            enemy.column,
            enemy.row,
            context.camera_x,
            context.camera_y,
        )
        _draw_healing_aura(
            context.view_surface,
            aura_position[0],
            aura_position[1],
            current_time,
            aura_seed,
        )

    for enemy in living_enemies:
        if enemy.type != "priest_ghost":
            continue

        draw_priest_ghost_attack_effects(
            context.view_surface,
            enemy,
            current_time,
            ACT_THREE_TILE_SIZE,
            context.camera_x,
            context.camera_y,
        )

    for enemy in sorted(
            rendered_enemies,
            key=lambda living_enemy: (
                    living_enemy.row
                    + living_enemy.footprint_height
                    - 1
            ),
    ):
        if enemy.type == "the_penitent_blade":
            from acts.act_three.presentation.enemies.penitent_blade import draw_penitent

            draw_penitent(context, assets, enemy, current_time)
            continue
        if enemy.type == LANTERN_WARDEN_TYPE:
            draw_lantern_warden(
                context,
                assets,
                enemy,
                current_time,
            )
            stun_started_at = stun_visuals.get(id(enemy))
            if enemy.health > 0 and stun_started_at is not None:
                world_position = _enemy_world_position(enemy, current_time, ACT_THREE_TILE_SIZE)
                draw_act_three_enemy_stun(
                    context.view_surface,
                    (world_position[0] - context.camera_x, world_position[1] - context.camera_y),
                    ACT_THREE_TILE_SIZE * enemy.footprint_width,
                    current_time,
                    stun_started_at,
                    fonts["sidebar_numbers"],
                )
            continue

        enemy_world_position = _enemy_world_position(
            enemy,
            current_time,
            ACT_THREE_TILE_SIZE,
        )
        enemy_position = (
            enemy_world_position[0] - context.camera_x,
            enemy_world_position[1] - context.camera_y,
        )

        enemy_sprite = _enemy_sprite(
            assets,
            enemy,
            current_time,
            floor.visual_seed,
        )
        if enemy.type == "goblin":
            enemy_sprite = emerging_goblin_sprite(enemy_sprite, enemy, current_time)
            draw_goblin_summoning(
                context.view_surface, enemy, enemy_position, current_time,
                ACT_THREE_TILE_SIZE, fonts["world_ritual"],
            )
        _draw_enemy_movement_effects(
            context.view_surface,
            assets,
            enemy,
            current_time,
            ACT_THREE_TILE_SIZE,
            context.camera_x,
            context.camera_y,
        )

        if enemy.type == "priest_ghost":
            draw_priest_ghost_rebirth_effect(
                context.view_surface,
                enemy,
                enemy_position,
                current_time,
                ACT_THREE_TILE_SIZE,
            )

        if enemy.health > 0:
            draw_actor_shadow(
                context.view_surface,
                enemy_sprite,
                enemy_position,
                ACT_THREE_TILE_SIZE,
                floor.torches,
                context.camera_x,
                context.camera_y,
                (
                    "enemy",
                    enemy.type,
                    enemy_sprite.get_size(),
                ),
            )


        draw_armored_presence(context.view_surface, enemy, enemy_position, ACT_THREE_TILE_SIZE, current_time)
        if enemy.health > 0 and enemy.binding_turns > 0:
            draw_binding_chains(
                context.view_surface, enemy_position,
                ACT_THREE_TILE_SIZE * enemy.footprint_width,
                ACT_THREE_TILE_SIZE * enemy.footprint_height,
                current_time, foreground=False,
            )
        _draw_enemy_hit_feedback(
            context.view_surface,
            enemy_sprite,
            enemy_position,
            enemy,
            current_time,
            fonts["sidebar_numbers"],
        )
        stun_started_at = stun_visuals.get(id(enemy))
        from acts.act_three.presentation.enemies.armored import draw_armor_impact

        draw_armored_presence(context.view_surface, enemy, enemy_position, ACT_THREE_TILE_SIZE,
                              current_time, foreground=True)
        draw_armor_impact(context.view_surface, enemy, enemy_position, current_time)
        if enemy.type == "goblin":
            draw_goblin_summoning(
                context.view_surface, enemy, enemy_position, current_time,
                ACT_THREE_TILE_SIZE, fonts["world_ritual"], foreground=True,
            )
        if enemy.health > 0 and enemy.binding_turns > 0:
            draw_binding_chains(
                context.view_surface, enemy_position,
                ACT_THREE_TILE_SIZE * enemy.footprint_width,
                ACT_THREE_TILE_SIZE * enemy.footprint_height,
                current_time,
            )
        rune_trial = floor.rune_trial
        if rune_trial is not None and enemy.health > 0 and enemy in rune_trial["enemies"]:
            from acts.act_three.presentation.rune_trial import draw_runebound_aura

            draw_runebound_aura(context.view_surface, enemy_position, ACT_THREE_TILE_SIZE,
                               current_time, _stable_text_seed(enemy.name), rune_trial["started_at"])
        if enemy.health > 0 and stun_started_at is not None:
            draw_act_three_enemy_stun(
                context.view_surface,
                enemy_position,
                ACT_THREE_TILE_SIZE,
                current_time,
                stun_started_at,
                fonts["sidebar_numbers"],
            )
        if enemy.health > 0 and enemy.curse_turns > 0:
            draw_warlock_curse_status(
                context.view_surface,
                enemy_position[0],
                enemy_position[1],
                current_time,
                floor.visual_seed
                ^ _stable_text_seed(
                    f"curse:{enemy.name}"
                ),
                enemy.curse_turns,
                fonts["sidebar_numbers"],
            )
        if enemy.health > 0 and enemy.madness_turns > 0:
            from acts.act_three.presentation.warlock.rune_effects import draw_madness_status

            draw_madness_status(context.view_surface, enemy_position, enemy.footprint_width,
                                current_time, enemy.madness_turns, fonts["sidebar_numbers"])
        if enemy.health > 0 and enemy.possessed_by_summoner:
            from acts.act_three.presentation.summoner.rune_effects import draw_possession_mark

            draw_possession_mark(context.view_surface, enemy_position, enemy.footprint_width, current_time,
                                  height=enemy.footprint_height)
        if enemy.health > 0 and enemy.is_aggro and not enemy.possessed_by_summoner and not enemy.is_armored:
            pygame.draw.rect(
                context.view_surface,
                DANGER_BORDER_COLOR,
                (
                    enemy_position[0] + 3,
                    enemy_position[1] + 3,
                    ACT_THREE_TILE_SIZE - 6,
                    ACT_THREE_TILE_SIZE - 6,
                ),
                width=2,
                border_radius=5,
            )

        if enemy.health > 0:
            draw_sentinel_status(
                context.view_surface,
                enemy,
                enemy_position,
                current_time,
                ACT_THREE_TILE_SIZE,
            )
            overlay_position = enemy_position
            if not enemy.hit_dodged and _enemy_hit_feedback_active(enemy, current_time):
                offset_x, offset_y = _enemy_hit_offset(enemy, current_time - enemy.hit_animation_started_at)
                overlay_position = (enemy_position[0] + offset_x, enemy_position[1] + offset_y)
            register_enemy_overlay(
                context, enemy, enemy_sprite, overlay_position,
                health_rectangle=pygame.Rect(enemy_position[0] + 7, enemy_position[1] + 56, ACT_THREE_TILE_SIZE - 14, 5),
            )
