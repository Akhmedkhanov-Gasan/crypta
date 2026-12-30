import math
from acts.act_three.abilities.berserker_runes import spin_duration
from acts.act_three.abilities.summoner_runes import familiar_is_away

import pygame
from acts.act_three.presentation.level_up import draw_level_up_foreground, draw_level_up_ground
from acts.act_three.combat.pacing import PLAYER_BASIC_ATTACK_DURATION_MS

from acts.act_three.presentation.trials.assassin_effects import draw_trial_seal_effects
from acts.act_three.presentation.trials.archer import draw_layer as draw_piercing_layer, draw_overlay as draw_piercing_overlay
from acts.act_three.presentation.trials.berserker import draw_overlay as draw_crushing_overlay

from acts.act_three.presentation.trials.assassin import (
    draw_trial_detection,
    draw_trial_layer,
    draw_trial_lighting,
)

from acts.act_three.presentation.paladin.attack_effects import (
    draw_paladin_attack_effects,
)
from acts.act_three.presentation.summoner.animation import (
    SUMMONER_ATTACK_DURATION_MS,
)
from acts.act_three.presentation.summoner.familiar import (
    SUMMONER_FAMILIAR_ATTACK_DURATION_MS,
    SUMMONER_FAMILIAR_MOVE_DURATION_MS,
    draw_summoner_familiar_attack_effect,
    draw_summoner_familiar_aura,
    summoner_familiar_death_active,
    summoner_familiar_direction,
    summoner_familiar_is_moving,
    summoner_familiar_sprite,
    summoner_familiar_summon_active,
)
from acts.act_three.presentation.summoner.summon_effect import (
    draw_summoner_familiar_summon_effect,
)
from acts.act_three.presentation.summoner.projectile import (
    draw_summoner_bird_attack,
)
from acts.act_three.presentation.paladin.block import (
    draw_player_block_effect,
)
from acts.act_three.presentation.warlock.aim_effect import draw_warlock_aim_effect
from acts.act_three.presentation.warlock.blood_magic import draw_blood_magic_feedback
from acts.act_three.presentation.world.context import (
    create_world_render_context,
)
from acts.act_three.presentation.world.enemies import (
    draw_world_enemies,
)
from acts.act_three.presentation.enemies.combat_visibility import (
    draw_enemy_health_overlays,
    draw_enemy_silhouettes,
)
from acts.act_three.presentation.npcs import draw_world_npcs
from acts.act_three.presentation.urn_effects import draw_urn_effect
from acts.act_three.presentation.world.consumables import draw_consumable_cells
from acts.act_three.presentation.items.stoneflesh import draw_protection_ward
from acts.act_three.presentation.items.fire_scorches import draw_fire_scorches
from acts.act_three.presentation.items.consumable_effects import (
    draw_consumable_effects,
    draw_player_consumable_status,
)
from acts.act_three.presentation.world.environment_objects import draw_breakable_environment_objects
from acts.act_three.presentation.world.loot import draw_loot_drops
from acts.act_three.presentation.world.chests import draw_chests
from acts.act_three.presentation.ore_ambient import draw_ore_ambient
from acts.act_three.mining.presentation import (
    draw_mining_feedback,
    draw_world_ores,
)
from acts.act_three.presentation.summoner.true_form import (
    summoner_true_form_visual_active,
)
from acts.act_three.presentation.summoner.true_form_effects import (
    draw_summoner_true_form_attack_effect,
    draw_summoner_true_form_aura,
    draw_summoner_true_form_foreground,
)
from acts.act_three.presentation.world.player_state import (
    create_player_render_state,
)
from acts.act_three.presentation.paladin.shield_charge import (
    draw_shield_charge_effect,
    shield_charge_motion_progress,
)
from acts.act_three.presentation.archer.aim_effect import (
    draw_archer_aim_effect,
)
from acts.act_three.presentation.summoner.aim_effect import (
    draw_summoner_aim_effect,
)
from acts.act_three.presentation.archer.barrage_zone import (
    BARRAGE_SHOT_MS,
    draw_barrage_shot,
)
from acts.act_three.presentation.archer.phantom_retinue import draw_phantom_retinue
from acts.act_three.presentation.archer.projectile import (
    PIERCING_TOTAL_MS,
    PIERCING_WINDUP_MS,
    PIERCING_TRAVEL_MS,
    draw_piercing_impact,
    draw_piercing_projectile,
)
from acts.act_three.presentation.paladin.sacred_ground import (
    draw_paladin_sacred_ground_cast_effect,
    draw_paladin_sacred_ground_lightnings,
)
from acts.act_three.presentation.world.player_sprite import (
    select_player_sprite,
)
from acts.act_three.presentation.world.player_position import (
    calculate_player_placement,
)
from acts.act_three.presentation.wait import draw_wait_feedback
from acts.act_three.presentation.warlock import (
    WARLOCK_CURSE_CAST_DURATION_MS,
    draw_warlock_curse_cast,
    draw_warlock_demon_smoke,
    draw_warlock_demon_transformation,
)
from acts.act_three.presentation.world.targeting import (
    draw_world_attack_markers,
    draw_world_targeting,
)
from acts.act_three.presentation.warrior.power_cleave import (
    draw_power_cleave_effect,
)
from acts.act_three.presentation.world.terrain import (
    draw_world_terrain,
)
from presentation.ground_items import draw_ground_items
from acts.act_three.presentation.tile_layers import (
    draw_fading_foreground_layers,
    draw_tile_layers,
    layer_names_by_prefix,
)
from acts.act_three.presentation.atmosphere import (
    draw_lit_atmosphere,
)
from acts.act_three.presentation.color_grading import (
    draw_act_three_color_grading,
)
from acts.act_three.presentation.view import (
    _draw_fog_of_war,
    _view_position,
)

from presentation.layout import (
    ACT_THREE_TILE_SIZE,
    ACT_THREE_VIEW_HEIGHT,
    ACT_THREE_VIEW_WIDTH,
    ACT_THREE_VIEW_X,
    ACT_THREE_VIEW_Y,
)
from acts.act_three.settings import (
    ASSASSIN_SHADOW_STEP_DURATION_MS,
    ARCHER_EMPOWERED_SHOT_PROJECTILE_MS,
    ARCHER_LEAP_DURATION_MS,
    BERSERKER_RAGE_CRITICAL_HEALTH_RATIO,
    BERSERKER_RAGE_INJURED_HEALTH_RATIO,
    BERSERKER_RENDING_SPIN_ANIMATION_MS,
    PALADIN_HOLY_HAND_EFFECT_MS,
    PALADIN_SHIELD_CHARGE_TOTAL_MS,
    BERSERKER_LAST_RAGE_ANIMATION_MS,
)
from settings import HEALTH_BAR_COLOR


_TORCH_LIGHT_SURFACE = None
_IDLE_FRAME_SEQUENCE = (0, 1, 2, 1)
_IDLE_TIMELINE_CYCLE_COUNT = 4
_MOVE_FRAME_COUNT = 2
_MOVE_FRAME_DURATION_MS = 90
_ATTACK_FRAME_DURATION_MS = PLAYER_BASIC_ATTACK_DURATION_MS
_TELEPORT_CAMERA_DURATION_MS = (
    ASSASSIN_SHADOW_STEP_DURATION_MS
)
_TOP_VOID_CORNER_Y_OFFSET = 47
_TOP_VOID_CORNER_X_OFFSETS = {
    "wall_corner_top_left": -18,
    "wall_corner_top_right": 18,
}
_TOP_VOID_DOUBLE_CORNER_CROP_WIDTH = 24


from presentation.control_effects import draw_player_control_effects
from acts.act_three.presentation.enemies.telegraphs import (
    draw_enemy_attack_directions,
)
from acts.act_three.presentation.blood.renderer import draw_blood_sprays
from acts.act_three.presentation.animation import (
    _stable_text_seed,
)
from acts.act_three.presentation.berserker import (
    draw_rending_spin_effect,
    draw_last_rage_activation_effect,
)
from acts.act_three.presentation.mage import (
    draw_act_three_arcane_burst_effect,
)
from acts.act_three.presentation.class_effects import (
    _draw_summoner_familiar_attack_glow,
    _draw_summoner_idle_lights,
    _draw_warlock_idle_flashes,
)
from acts.act_three.presentation.combat_effects import (
    _draw_archer_projectile,
    _draw_archer_death_echoes,
    _draw_archer_death_impact,
    _draw_attack_impact_flash,
    _draw_assassin_death_echoes,
    _draw_assassin_death_impact,
    _draw_berserker_death_echoes,
    _draw_berserker_death_impact,
    _draw_paladin_death_echoes,
    _draw_paladin_death_impact,
    _draw_warlock_death_echoes,
    _draw_warlock_death_impact,
    _draw_summoner_death_echoes,
    _draw_summoner_death_impact,
    _draw_familiar_hit_feedback,
    _draw_player_hit_feedback,
    _draw_player_hit_vignette,
    _familiar_hit_feedback_active,
    _draw_warlock_orb,
)
from acts.act_three.presentation.lighting import (
    draw_act_three_lighting,
    draw_actor_shadow,
    draw_torch_flame,
)
from acts.act_three.presentation.primitives import (
    _draw_health_bar,
)
from acts.act_three.presentation.status_effects import (
    _draw_assassin_invisibility_effect,
    _draw_berserker_last_rage_effect,
    _draw_berserker_rage_effect,
    _draw_paladin_holy_hand_glow,
    _draw_rogue_idle_particles,
    _draw_warlock_curse_aura,
    _draw_assassin_idle_smoke,
)
from acts.act_three.presentation.assassin import (
    draw_killing_spree_effects,
    draw_shadow_reflex_feedback,
    draw_killing_spree_target_marks,
    killing_spree_player_sprite,
)


def _draw_act_three_world(
    screen,
    game_state,
    fonts,
    assets,
    current_time,
    *,
    hide_player=False,
):
    context = create_world_render_context(
        game_state,
        assets,
        current_time,
    )

    floor = context.floor
    view_surface = context.view_surface
    view_width = context.view_width
    view_height = context.view_height
    camera_x = context.camera_x
    camera_y = context.camera_y
    first_column = context.first_column
    first_row = context.first_row
    last_column = context.last_column
    last_row = context.last_row
    tile_assets = context.tile_assets
    teleport_origin = context.teleport_origin
    transition_started_at = context.transition_started_at

    draw_world_terrain(context, game_state, current_time, hide_player=hide_player)
    from acts.act_three.presentation.bosses.confessor.effects import draw_ground as draw_confessor_ground

    draw_confessor_ground(context, current_time)
    draw_fire_scorches(context, assets)
    draw_trial_layer(context, "ground")
    draw_trial_layer(context, "back")
    draw_piercing_layer(context, "ground")
    draw_piercing_layer(context, "back")
    draw_world_targeting(
        context,
        game_state,
        assets,
        current_time,
    )
    draw_rending_spin_effect(
        view_surface,
        game_state.player,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    draw_world_attack_markers(
        context,
        game_state,
        current_time,
    )

    draw_consumable_cells(context, game_state, assets, current_time)
    draw_world_ores(context, assets)
    draw_breakable_environment_objects(context, current_time)
    draw_chests(context, assets["act_three_chest_frames"], current_time)
    from acts.act_three.bloody_altar.presentation import draw_world_altar

    draw_world_altar(context, current_time)
    from acts.act_three.revisit.presentation import draw_world as draw_revisit_world

    draw_revisit_world(context, assets, current_time)
    draw_world_enemies(
        context,
        game_state,
        fonts,
        assets,
        current_time,
    )
    from acts.act_three.hidden_passages.presentation import draw_guide

    draw_guide(context, game_state, assets, current_time)
    draw_ground_items(
        view_surface,
        game_state,
        assets["ground_item_sprites"],
        current_time,
        ACT_THREE_TILE_SIZE,
        (-camera_x, -camera_y),
        pile_sprites=assets["act_three_item_pile_sprites"],
        highlight=True,
    )
    draw_loot_drops(context, assets["ground_item_sprites"], current_time, assets["act_three_item_pile_sprites"])
    draw_world_npcs(
        context,
        game_state,
        assets,
        current_time,
    )
    draw_ore_ambient(context, current_time)

    draw_archer_aim_effect(
        view_surface,
        game_state,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    draw_summoner_aim_effect(
        view_surface,
        game_state,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    draw_warlock_aim_effect(
        view_surface,
        game_state,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )

    draw_paladin_sacred_ground_lightnings(
        view_surface,
        game_state.player,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )

    player_state = create_player_render_state(
        game_state.player,
        teleport_origin,
        transition_started_at,
        current_time,
    )
    player_subclass = player_state.subclass
    attack_elapsed = player_state.attack_elapsed
    leap_origin = player_state.leap_origin
    leap_started_at = player_state.leap_started_at
    leap_elapsed = player_state.leap_elapsed
    leap_active = player_state.leap_active
    berserker_leap_origin = player_state.berserker_leap_origin
    berserker_leap_started_at = (
        player_state.berserker_leap_started_at
    )
    berserker_leap_elapsed = player_state.berserker_leap_elapsed
    berserker_spin_active = (
        player_state.berserker_spin_active
    )
    last_rage_elapsed = player_state.last_rage_elapsed
    last_rage_activation_active = (
        player_state.last_rage_activation_active
    )
    shield_charge_origin = player_state.shield_charge_origin
    shield_charge_started_at = player_state.shield_charge_started_at
    shield_charge_elapsed = player_state.shield_charge_elapsed
    shield_charge_active = player_state.shield_charge_active
    shadow_step_active = player_state.shadow_step_active
    player_death_elapsed = player_state.death_elapsed
    player_sprite, _ = select_player_sprite(
        context,
        player_state,
        game_state.player,
        assets,
        current_time,
        _ATTACK_FRAME_DURATION_MS,
    )
    if game_state.act_three.awakening is not None:
        from acts.act_three.awakening.presentation import awakening_player_sprite

        scene_sprite = awakening_player_sprite(game_state, assets)
        if scene_sprite is not None:
            player_sprite = scene_sprite
    player_placement = calculate_player_placement(
        context,
        player_state,
        game_state.player,
        player_sprite,
        current_time,
    )
    player_sprite = player_placement.sprite
    player_position = player_placement.position
    leap_progress = player_placement.leap_progress
    leap_start_position = player_placement.leap_start_position
    leap_end_position = player_placement.leap_end_position
    shield_charge_progress = (
        player_placement.shield_charge_progress
    )
    shield_charge_start_position = (
        player_placement.shield_charge_start_position
    )
    if player_subclass in ("archer", "assassin"):
        player_sprite = player_sprite.copy()
        light_color = (
            (15, 16, 10)
            if player_subclass == "archer"
            else (10, 12, 18)
        )
        player_sprite.fill(
            light_color,
            special_flags=pygame.BLEND_RGB_ADD,
        )

    if game_state.player.invisibility_turns > 0:
        player_sprite = player_sprite.copy()
        player_sprite.set_alpha(105)
    else:
        player_sprite = player_sprite.copy()
        player_sprite.set_alpha(255)

    from acts.act_three.trials.summoner import aboard

    if aboard(floor.summoner_trial, current_time):
        player_sprite.fill((0, 0, 0, 0))

    if (
        player_subclass == "assassin"
        and game_state.player.ultimate_animation_active
    ):
        killing_spree_sprite = (
            killing_spree_player_sprite(
                game_state.player,
                floor,
                assets,
                current_time,
            )
        )
        if killing_spree_sprite is not None:
            player_sprite = killing_spree_sprite

    player_sprite, player_position = draw_player_control_effects(
        view_surface,
        player_sprite,
        player_position,
        _view_position(
            floor.player_column,
            floor.player_row,
            camera_x,
            camera_y,
        ),
        game_state.player,
        current_time,
        ACT_THREE_TILE_SIZE,
    )

    from acts.act_three.hidden_passages.presentation import player_entry

    player_sprite, player_position = player_entry(context, game_state, player_sprite, player_position)
    from acts.act_three.presentation.enemies.penitent_blade import player_throw_sprite

    player_sprite, player_position = player_throw_sprite(
        context, assets, game_state, player_sprite, player_position, current_time,
    )

    if hide_player:
        player_sprite = pygame.Surface(player_sprite.get_size(), pygame.SRCALPHA)

    if (
        player_death_elapsed is None
    ):
        shadow_sprite = player_sprite
        shadow_position = player_position
        if game_state.player.act_three.mining is not None:
            sprite_offset = player_sprite.get_height() - ACT_THREE_TILE_SIZE
            shadow_sprite = player_sprite.subsurface(
                pygame.Rect(
                    0,
                    sprite_offset,
                    player_sprite.get_width(),
                    ACT_THREE_TILE_SIZE,
                )
            )
            shadow_position = (
                player_position[0],
                player_position[1] + sprite_offset,
            )
        draw_actor_shadow(
            view_surface,
            shadow_sprite,
            shadow_position,
            ACT_THREE_TILE_SIZE,
            floor.torches,
            camera_x,
            camera_y,
            (
                "player",
                player_subclass,
                shadow_sprite.get_size(),
            ),
        )
    player_effect_position = (
        player_position[0],
        player_position[1] + player_sprite.get_height() - ACT_THREE_TILE_SIZE,
    )
    player_ward_bounds = player_sprite.get_bounding_rect(min_alpha=32).move(
        round(player_position[0]), round(player_position[1]),
    )
    draw_level_up_ground(
        view_surface, game_state.player, player_effect_position, current_time, assets,
    )
    draw_paladin_sacred_ground_cast_effect(
        view_surface,
        game_state.player,
        player_effect_position,
        current_time,
        ACT_THREE_TILE_SIZE,
    )

    if player_subclass == "paladin" and game_state.player.health > 0:
        from acts.act_three.presentation.paladin.rune_effects import draw_paladin_rune_effects

        draw_paladin_rune_effects(view_surface, game_state.player, player_effect_position,
                                  camera_x, camera_y, current_time)

    if not hide_player and game_state.player.health > 0:
        draw_protection_ward(view_surface, player_ward_bounds,
                             game_state.player.act_two.stoneflesh_hits, current_time)
    _draw_player_hit_feedback(
        view_surface,
        player_sprite,
        player_position,
        game_state.player,
        floor.player_column,
        floor.player_row,
        current_time,
        fonts["sidebar_numbers"],
    )
    if not hide_player and game_state.player.health > 0:
        draw_protection_ward(view_surface, player_ward_bounds,
                             game_state.player.act_two.stoneflesh_hits, current_time, foreground=True)
    draw_blood_magic_feedback(
        view_surface, game_state, player_sprite, player_position,
        fonts["sidebar_numbers"], current_time,
    )
    draw_mining_feedback(
        context,
        game_state,
        assets,
        fonts["sidebar_numbers"],
        current_time,
    )
    draw_act_three_arcane_burst_effect(
        view_surface,
        game_state,
        player_position,
        camera_x,
        camera_y,
        ACT_THREE_TILE_SIZE,
        current_time,
    )
    curse_target = (
        game_state.player.warlock_curse_effect_target
    )
    curse_started_at = (
        game_state.player.warlock_curse_started_at
    )
    curse_elapsed = current_time - curse_started_at

    if (
        player_subclass == "warlock"
        and curse_target is not None
        and curse_started_at > 0
        and 0
        <= curse_elapsed
        < WARLOCK_CURSE_CAST_DURATION_MS
    ):
        from acts.act_three.rune_master.definitions import has_ability_rune

        draw_warlock_curse_cast(
            view_surface,
            player_position,
            _view_position(
                curse_target[0],
                curse_target[1],
                camera_x,
                camera_y,
            ),
            current_time,
            curse_started_at,
            madness=has_ability_rune(game_state.player, "rune_of_madness"),
        )
    elif (
        curse_target is not None
        and curse_started_at > 0
        and curse_elapsed
        >= WARLOCK_CURSE_CAST_DURATION_MS
    ):
        game_state.player.warlock_curse_effect_target = None
        game_state.player.warlock_curse_started_at = 0
    if last_rage_activation_active:
        from acts.act_three.presentation.berserker.effect_brushes import ASH, BLOOD

        draw_last_rage_activation_effect(
            view_surface,
            player_effect_position,
            last_rage_elapsed,
            BERSERKER_LAST_RAGE_ANIMATION_MS,
            ACT_THREE_TILE_SIZE,
            ASH if game_state.player.act_three.berserker_rage_rune == "rune_of_second_wind" else BLOOD,
        )

    if (
        player_subclass == "assassin"
        and game_state.player.invisibility_turns > 0
    ):
        _draw_assassin_invisibility_effect(
            view_surface,
            player_position[0],
            player_position[1],
            current_time,
            floor.visual_seed
            ^ _stable_text_seed("assassin:invisibility"),
        )

    if (
        player_subclass == "berserker"
        and game_state.player.health > 0
    ):
        last_rage_is_active = (
            game_state.player.berserker_last_rage_hits > 0
        )
        from acts.act_three.presentation.berserker.rune_effects import draw_berserker_rune_effects

        rune_rage_effect = draw_berserker_rune_effects(
            view_surface, game_state.player, player_effect_position, camera_x, camera_y, current_time,
        )
        if (
            last_rage_is_active
            and not last_rage_activation_active
            and not rune_rage_effect
        ):
            _draw_berserker_last_rage_effect(
                view_surface,
                player_effect_position[0],
                player_effect_position[1],
                current_time,
            )
        berserker_health_ratio = (
            game_state.player.health
            / game_state.player.max_health
        )
        if last_rage_is_active:
            berserker_rage_stage = 0
        elif (
            berserker_health_ratio
            <= BERSERKER_RAGE_CRITICAL_HEALTH_RATIO
        ):
            berserker_rage_stage = 2
        elif (
            berserker_health_ratio
            <= BERSERKER_RAGE_INJURED_HEALTH_RATIO
        ):
            berserker_rage_stage = 1
        else:
            berserker_rage_stage = 0
        _draw_berserker_rage_effect(
            view_surface,
            player_effect_position[0],
            player_effect_position[1],
            current_time,
            berserker_rage_stage,
        )

    holy_hand_elapsed = (
        current_time
        - game_state.player.paladin_holy_hand_started_at
    )
    if (
        player_subclass == "paladin"
        and game_state.player.paladin_holy_hand_started_at > 0
        and 0
        <= holy_hand_elapsed
        < PALADIN_HOLY_HAND_EFFECT_MS
    ):
        _draw_paladin_holy_hand_glow(
            view_surface,
            player_sprite,
            player_position[0],
            player_position[1],
            holy_hand_elapsed,
        )

    if leap_active and leap_start_position is not None:
        for lag, alpha in (
            (0.12, 105),
            (0.24, 65),
            (0.36, 30),
        ):
            ghost_progress = max(0, leap_progress - lag)
            ghost_eased_progress = 1 - (1 - ghost_progress) ** 3
            ghost_position = (
                round(
                    leap_start_position[0]
                    + (
                        leap_end_position[0]
                        - leap_start_position[0]
                    )
                    * ghost_eased_progress
                ),
                round(
                    leap_start_position[1]
                    + (
                        leap_end_position[1]
                        - leap_start_position[1]
                    )
                    * ghost_eased_progress
                    - math.sin(math.pi * ghost_progress) * 8
                ),
            )
            ghost_sprite = player_sprite.copy()
            ghost_sprite.fill(
                (15, 55, 35),
                special_flags=pygame.BLEND_RGB_ADD,
            )
            ghost_sprite.set_alpha(alpha)
            view_surface.blit(ghost_sprite, ghost_position)

    if (
        shield_charge_active
        and shield_charge_start_position is not None
    ):
        draw_shield_charge_effect(
            view_surface,
            shield_charge_start_position,
            leap_end_position,
            player_position,
            shield_charge_elapsed,
            ACT_THREE_TILE_SIZE,
            game_state.player.facing_direction,
        )

        for delay, alpha in (
            (65, 64),
            (130, 28),
        ):
            ghost_progress = shield_charge_motion_progress(
                shield_charge_elapsed - delay
            )
            if ghost_progress <= 0 or shield_charge_start_position == leap_end_position:
                continue

            ghost_position = (
                round(
                    shield_charge_start_position[0]
                    + (
                        leap_end_position[0]
                        - shield_charge_start_position[0]
                    )
                    * ghost_progress
                ),
                round(
                    shield_charge_start_position[1]
                    + (
                        leap_end_position[1]
                        - shield_charge_start_position[1]
                    )
                    * ghost_progress
                ),
            )
            ghost_sprite = player_sprite.copy()
            ghost_sprite.fill(
                (12, 5, 10),
                special_flags=pygame.BLEND_RGB_ADD,
            )
            ghost_sprite.set_alpha(alpha)
            view_surface.blit(
                ghost_sprite,
                ghost_position,
            )

    if (
        player_subclass == "berserker"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_berserker_death_echoes(
            view_surface,
            assets,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "paladin"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_paladin_death_echoes(
            view_surface,
            assets,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "assassin"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_assassin_death_echoes(
            view_surface,
            assets,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "archer"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_archer_death_echoes(
            view_surface,
            assets,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "warlock"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_warlock_death_echoes(
            view_surface,
            assets,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "summoner"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_summoner_death_echoes(
            view_surface,
            assets,
            player_position,
            game_state.player,
            current_time,
        )

    draw_player_block_effect(
        view_surface,
        game_state.player,
        (
            player_position[0] + ACT_THREE_TILE_SIZE // 2,
            player_position[1] + ACT_THREE_TILE_SIZE // 2,
        ),
        current_time,
        ACT_THREE_TILE_SIZE,
        fonts["sidebar_numbers"],
    )

    if (
        player_subclass == "berserker"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_berserker_death_impact(
            view_surface,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "paladin"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_paladin_death_impact(
            view_surface,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "assassin"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_assassin_death_impact(
            view_surface,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "archer"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_archer_death_impact(
            view_surface,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "warlock"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_warlock_death_impact(
            view_surface,
            player_position,
            game_state.player,
            current_time,
        )
    elif (
        player_subclass == "summoner"
        and player_death_elapsed is not None and not hide_player
    ):
        _draw_summoner_death_impact(
            view_surface,
            player_position,
            game_state.player,
            current_time,
        )

    familiar_position = game_state.player.summoner_familiar_position
    if (
        player_subclass == "summoner"
        and game_state.player.summoner_familiar_active
        and familiar_position is not None
        and game_state.player.act_three.summoner_possession_host is None
    ):
        familiar_attack_elapsed = (
            current_time
            - game_state.player.summoner_familiar_attack_started_at
        )
        familiar_direction = summoner_familiar_direction(
            game_state.player
        )
        familiar_moving = summoner_familiar_is_moving(
            game_state.player,
            current_time,
        )
        familiar_sprite = summoner_familiar_sprite(
            assets,
            game_state.player,
            current_time,
            familiar_direction,
        )
        familiar_render_position = _view_position(
            familiar_position[0],
            familiar_position[1],
            camera_x,
            camera_y,
        )
        familiar_origin = (
            game_state.player.summoner_familiar_movement_origin
        )
        familiar_move_elapsed = (
            current_time
            - game_state.player.summoner_familiar_movement_started_at
        )
        if familiar_moving:
            move_progress = (
                familiar_move_elapsed
                / SUMMONER_FAMILIAR_MOVE_DURATION_MS
            )
            move_progress = (
                move_progress
                * move_progress
                * (3 - 2 * move_progress)
            )
            origin_position = _view_position(
                familiar_origin[0],
                familiar_origin[1],
                camera_x,
                camera_y,
            )
            familiar_render_position = (
                round(
                    origin_position[0]
                    + (
                        familiar_render_position[0]
                        - origin_position[0]
                    )
                    * move_progress
                ),
                round(
                    origin_position[1]
                    + (
                        familiar_render_position[1]
                        - origin_position[1]
                    )
                    * move_progress
                ),
            )
        summon_active = summoner_familiar_summon_active(
            game_state.player,
            current_time,
        )
        true_form_visual_active = (
            summoner_true_form_visual_active(
                game_state.player,
                current_time,
            )
        )

        if summon_active:
            draw_summoner_familiar_summon_effect(
                view_surface,
                familiar_render_position,
                current_time,
                game_state.player.summoner_familiar_summoned_at,
            )
        elif true_form_visual_active:
            draw_summoner_true_form_aura(
                view_surface,
                familiar_render_position,
                game_state.player,
                current_time,
                familiar_moving,
            )
        else:
            if game_state.player.act_three.summoner_familiar_mode == "totem":
                from acts.act_three.presentation.summoner.rune_effects import draw_totem_aura

                draw_totem_aura(view_surface, familiar_render_position, game_state.player, current_time)
            else:
                draw_summoner_familiar_aura(view_surface, familiar_render_position, current_time,
                                            familiar_direction, familiar_moving)

        _draw_familiar_hit_feedback(
            view_surface,
            familiar_sprite,
            familiar_render_position,
            game_state.player,
            familiar_position[0],
            familiar_position[1],
            current_time,
            fonts["sidebar_numbers"],
        )

        if true_form_visual_active:
            draw_summoner_true_form_foreground(
                view_surface,
                familiar_render_position,
                game_state.player,
                current_time,
            )
        if (
            0
            <= familiar_attack_elapsed
            < SUMMONER_FAMILIAR_ATTACK_DURATION_MS
        ):
            _draw_summoner_familiar_attack_glow(
                view_surface,
                familiar_render_position[0],
                familiar_render_position[1],
                current_time,
            )

            familiar_attack_target = (
                game_state.player.summoner_familiar_attack_target
            )
            if familiar_attack_target is not None:
                familiar_attack_target_position = _view_position(
                    familiar_attack_target[0],
                    familiar_attack_target[1],
                    camera_x,
                    camera_y,
                )
                if game_state.player.summoner_true_form_active:
                    draw_summoner_true_form_attack_effect(
                        view_surface,
                        familiar_render_position,
                        familiar_attack_target_position,
                        current_time,
                        game_state.player.summoner_familiar_attack_started_at,
                    )
                else:
                    draw_summoner_familiar_attack_effect(
                        view_surface,
                        familiar_render_position,
                        familiar_attack_target_position,
                        current_time,
                        game_state.player.summoner_familiar_attack_started_at,
                    )

        if game_state.player.summoner_familiar_max_health > 0:
            _draw_health_bar(
                view_surface,
                familiar_render_position[0],
                familiar_render_position[1],
                game_state.player.summoner_familiar_health,
                game_state.player.summoner_familiar_max_health,
                HEALTH_BAR_COLOR,
            )
    elif (
        player_subclass == "summoner"
        and game_state.player.act_three.summoner_familiar_mode != "possession"
        and (
            _familiar_hit_feedback_active(
                game_state.player,
                current_time,
            )
            or summoner_familiar_death_active(
                game_state.player,
                current_time,
            )
        )
        and game_state.player.summoner_familiar_hit_position
        is not None
    ):
        defeated_familiar_position = (
            game_state.player.summoner_familiar_hit_position
        )
        familiar_render_position = _view_position(
            defeated_familiar_position[0],
            defeated_familiar_position[1],
            camera_x,
            camera_y,
        )
        familiar_direction = summoner_familiar_direction(
            game_state.player
        )
        familiar_sprite = summoner_familiar_sprite(
            assets,
            game_state.player,
            current_time,
            familiar_direction,
        )
        _draw_familiar_hit_feedback(
            view_surface,
            familiar_sprite,
            familiar_render_position,
            game_state.player,
            defeated_familiar_position[0],
            defeated_familiar_position[1],
            current_time,
            fonts["sidebar_numbers"],
        )
    draw_phantom_retinue(
        view_surface, assets, game_state, camera_x, camera_y,
        current_time, ACT_THREE_TILE_SIZE,
    )
    if player_subclass == "summoner":
        from acts.act_three.presentation.summoner.manifestation import draw_manifestation

        draw_manifestation(view_surface, assets, game_state, camera_x, camera_y, current_time)
        from acts.act_three.presentation.summoner.rune_effects import draw_summoner_rune_effects

        draw_summoner_rune_effects(view_surface, game_state, player_effect_position, camera_x, camera_y, current_time)
        from acts.act_three.presentation.summoner.binding_effects import draw_familiar_recall

        draw_familiar_recall(view_surface, game_state, player_effect_position, assets, camera_x, camera_y, current_time)
    active_barrage_shots = []
    for barrage_shot in game_state.player.archer_barrage_shots:
        if barrage_shot.started_at <= 0:
            active_barrage_shots.append(barrage_shot)
            continue

        elapsed = current_time - barrage_shot.started_at
        if not 0 <= elapsed < BARRAGE_SHOT_MS:
            continue

        active_barrage_shots.append(barrage_shot)
        target_position = _view_position(
            barrage_shot.target[0],
            barrage_shot.target[1],
            camera_x,
            camera_y,
        )
        draw_barrage_shot(
            view_surface,
            assets,
            target_position,
            elapsed,
            ACT_THREE_TILE_SIZE,
            barrage_shot.direction,
            (
                barrage_shot.started_at
                ^ (barrage_shot.target[0] * 73856093)
                ^ (barrage_shot.target[1] * 19349663)
            ),
        )

    game_state.player.archer_barrage_shots = (
        active_barrage_shots
    )

    if (
        player_subclass == "archer"
        and leap_origin is not None
        and leap_started_at > 0
        and leap_elapsed >= ARCHER_LEAP_DURATION_MS
    ):
        game_state.player.archer_leap_origin = None
        game_state.player.archer_leap_started_at = 0
    if (
        player_subclass == "berserker"
        and berserker_leap_origin is not None
        and berserker_leap_started_at > 0
        and berserker_leap_elapsed
        >= spin_duration(game_state.player)
    ):
        game_state.player.berserker_crushing_leap_origin = None
        game_state.player.berserker_crushing_leap_started_at = 0
        game_state.player.berserker_crushing_leap_preview_cells.clear()
        game_state.player.act_three.berserker_devastation_active = False
    if (
        player_subclass == "paladin"
        and shield_charge_origin is not None
        and shield_charge_started_at > 0
        and shield_charge_elapsed
        >= PALADIN_SHIELD_CHARGE_TOTAL_MS
    ):
        game_state.player.paladin_shield_charge_origin = None
        game_state.player.paladin_shield_charge_started_at = 0

    piercing_target = (
        game_state.player.archer_piercing_effect_target
    )
    piercing_started_at = (
        game_state.player.archer_piercing_effect_started_at
    )
    piercing_elapsed = current_time - piercing_started_at

    if (
        player_subclass == "archer"
        and piercing_target is not None
        and 0 <= piercing_elapsed < PIERCING_TOTAL_MS
    ):
        end_position = _view_position(
            piercing_target[0],
            piercing_target[1],
            camera_x,
            camera_y,
        )
        destination = (
            end_position[0] + ACT_THREE_TILE_SIZE // 2,
            end_position[1] + ACT_THREE_TILE_SIZE // 2,
        )
        origin = (
            player_position[0] + ACT_THREE_TILE_SIZE // 2,
            player_position[1] + ACT_THREE_TILE_SIZE // 2,
        )

        if (
            PIERCING_WINDUP_MS
            <= piercing_elapsed
            < PIERCING_WINDUP_MS + PIERCING_TRAVEL_MS
        ):
            draw_piercing_projectile(
                view_surface,
                origin,
                destination,
                (
                    piercing_elapsed - PIERCING_WINDUP_MS
                ) / PIERCING_TRAVEL_MS,
                ACT_THREE_TILE_SIZE,
            )
        elif piercing_elapsed >= (
            PIERCING_WINDUP_MS + PIERCING_TRAVEL_MS
        ):
            draw_piercing_impact(
                view_surface,
                destination,
                ACT_THREE_TILE_SIZE,
                (
                    piercing_elapsed
                    - PIERCING_WINDUP_MS
                    - PIERCING_TRAVEL_MS
                ) / (
                    PIERCING_TOTAL_MS
                    - PIERCING_WINDUP_MS
                    - PIERCING_TRAVEL_MS
                ),
            )
    elif (
        piercing_target is not None
        and piercing_elapsed >= PIERCING_TOTAL_MS
    ):
        game_state.player.archer_piercing_effect_target = None
        game_state.player.archer_piercing_effect_started_at = 0
    empowered_target = game_state.player.archer_empowered_shot_target
    empowered_started_at = game_state.player.archer_empowered_shot_started_at
    empowered_elapsed = current_time - empowered_started_at
    ordinary_target = (
        game_state.player_attack_targets[0]
        if game_state.player_attack_targets
        else None
    )
    ordinary_started_at = game_state.player.attack_animation_started_at
    ordinary_origin = player_position
    environment_attack = game_state.player.act_three.environment_attack
    if environment_attack is not None:
        started_at, floor_index, origin_cell, target_cell = environment_attack
        if started_at == ordinary_started_at and floor_index == game_state.floor_index:
            ordinary_origin = _view_position(*origin_cell, camera_x, camera_y)
            ordinary_target = target_cell
    ordinary_elapsed = current_time - ordinary_started_at
    if (
        player_subclass == "archer"
        and empowered_target is not None
        and empowered_started_at
        and 0 <= empowered_elapsed < ARCHER_EMPOWERED_SHOT_PROJECTILE_MS
    ):
        target_position = _view_position(
            empowered_target[0],
            empowered_target[1],
            camera_x,
            camera_y,
        )
        origin = (
            player_position[0] + ACT_THREE_TILE_SIZE // 2,
            player_position[1] + ACT_THREE_TILE_SIZE // 2,
        )
        destination = (
            target_position[0] + ACT_THREE_TILE_SIZE // 2,
            target_position[1] + ACT_THREE_TILE_SIZE // 2,
        )
        progress = min(1, empowered_elapsed / ARCHER_EMPOWERED_SHOT_PROJECTILE_MS)
        _draw_archer_projectile(
            view_surface,
            assets["archer_empowered_shot_arrow"],
            origin,
            destination,
            progress,
            empowered=True,
            current_time=current_time,
        )
    elif (
        player_subclass == "archer"
        and empowered_target is not None
        and empowered_started_at
        and empowered_elapsed >= ARCHER_EMPOWERED_SHOT_PROJECTILE_MS
    ):
        game_state.player.archer_empowered_shot_target = None
        game_state.player.archer_empowered_shot_started_at = 0

    if (
        player_subclass == "archer"
        and empowered_target is None
        and ordinary_target is not None
        and 0 <= ordinary_elapsed < _ATTACK_FRAME_DURATION_MS
    ):
        target_position = _view_position(
            ordinary_target[0],
            ordinary_target[1],
            camera_x,
            camera_y,
        )
        origin = (
            ordinary_origin[0] + ACT_THREE_TILE_SIZE // 2,
            ordinary_origin[1] + ACT_THREE_TILE_SIZE // 2,
        )
        destination = (
            target_position[0] + ACT_THREE_TILE_SIZE // 2,
            target_position[1] + ACT_THREE_TILE_SIZE // 2,
        )
        _draw_archer_projectile(
            view_surface,
            assets["archer_empowered_shot_arrow"],
            origin,
            destination,
            min(
                1,
                ordinary_elapsed / _ATTACK_FRAME_DURATION_MS,
            ),
        )
    elif (
        player_subclass == "warlock"
        and ordinary_target is not None
        and 0 <= ordinary_elapsed < _ATTACK_FRAME_DURATION_MS
    ):
        target_position = _view_position(
            ordinary_target[0],
            ordinary_target[1],
            camera_x,
            camera_y,
        )
        _draw_warlock_orb(
            view_surface,
            (
                ordinary_origin[0]
                + ACT_THREE_TILE_SIZE // 2,
                ordinary_origin[1]
                + ACT_THREE_TILE_SIZE // 2,
            ),
            (
                target_position[0]
                + ACT_THREE_TILE_SIZE // 2,
                target_position[1]
                + ACT_THREE_TILE_SIZE // 2,
            ),
            min(
                1,
                ordinary_elapsed / _ATTACK_FRAME_DURATION_MS,
            ),
            current_time,
        )
    elif (
        player_subclass == "summoner"
        and not familiar_is_away(game_state.player)
        and ordinary_target is not None
        and 0
        <= ordinary_elapsed
        < SUMMONER_ATTACK_DURATION_MS
    ):
        target_position = _view_position(
            ordinary_target[0],
            ordinary_target[1],
            camera_x,
            camera_y,
        )
        draw_summoner_bird_attack(
            view_surface,
            (
                ordinary_origin[0]
                + ACT_THREE_TILE_SIZE // 2,
                ordinary_origin[1]
                + ACT_THREE_TILE_SIZE // 2,
            ),
            (
                target_position[0]
                + ACT_THREE_TILE_SIZE // 2,
                target_position[1]
                + ACT_THREE_TILE_SIZE // 2,
            ),
            ordinary_elapsed,
            ACT_THREE_TILE_SIZE,
            current_time,
        )

    if (
        teleport_origin is not None
        and transition_started_at
        and current_time - transition_started_at
        >= _TELEPORT_CAMERA_DURATION_MS
    ):
        game_state.player.teleport_camera_origin = None
        game_state.player.teleport_transition_started_at = 0

    power_cleave_attack = draw_power_cleave_effect(
        view_surface,
        game_state.player,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    if not power_cleave_attack:
        draw_paladin_attack_effects(
            view_surface,
            game_state.player,
            player_position,
            game_state.player_attack_targets,
            camera_x,
            camera_y,
            current_time,
        )

    if (
        player_subclass in ("assassin", "archer", "warlock")
        and 0 <= attack_elapsed < _ATTACK_FRAME_DURATION_MS
    ):
        flash_color = {
            "archer": (80, 230, 120),
            "warlock": (195, 70, 245),
            "assassin": (155, 215, 255),
        }[player_subclass]
        for column, row in game_state.player_attack_targets:
            _draw_attack_impact_flash(
                view_surface,
                _view_position(
                    column,
                    row,
                    camera_x,
                    camera_y,
                ),
                current_time,
                game_state.player.attack_animation_started_at,
                flash_color,
            )

    if player_subclass == "assassin":
        draw_killing_spree_target_marks(
            view_surface,
            game_state.player,
            floor,
            camera_x,
            camera_y,
        )
    if player_subclass == "assassin":
        draw_killing_spree_effects(
            view_surface,
            game_state.player,
            floor,
            assets,
            current_time,
            camera_x,
            camera_y,
        )
    if (
        player_subclass == "assassin"
        and player_death_elapsed is None
        and not game_state.player.ultimate_animation_active
    ):
        _draw_assassin_idle_smoke(
            view_surface,
            player_position[0],
            player_position[1],
            current_time,
            (
                floor.visual_seed
                ^ _stable_text_seed("player:assassin:smoke")
            ),
        )
    elif player_subclass == "archer":
        _draw_rogue_idle_particles(
            view_surface,
            player_position[0],
            player_position[1],
            current_time,
            (
                floor.visual_seed
                ^ _stable_text_seed("player:archer:motes")
            ),
            player_subclass,
        )
    elif player_subclass == "warlock" and player_death_elapsed is None:
        from acts.act_three.presentation.warlock.rune_effects import draw_demon_rune_aura, draw_warlock_rune_links

        draw_warlock_rune_links(view_surface, game_state.player, player_effect_position, camera_x, camera_y, current_time)
        draw_warlock_demon_transformation(
            view_surface,
            game_state.player,
            player_effect_position,
            current_time,
        )
        if game_state.player.warlock_demon_form_active:
            rune_aura = draw_demon_rune_aura(view_surface, game_state.player, player_effect_position, current_time)
            if not rune_aura:
                draw_warlock_demon_smoke(
                    view_surface,
                    player_effect_position,
                    current_time,
                )
        else:
            _draw_warlock_idle_flashes(
                view_surface,
                player_position[0],
                player_position[1],
                current_time,
                (
                        floor.visual_seed
                        ^ _stable_text_seed(
                    "player:warlock:flashes"
                )
                ),
            )
    elif player_subclass == "summoner" and player_death_elapsed is None and not aboard(floor.summoner_trial, current_time):
        _draw_summoner_idle_lights(
            view_surface,
            player_effect_position[0],
            player_effect_position[1],
            current_time,
            (
                floor.visual_seed
                ^ _stable_text_seed(
                    "player:summoner:lights"
                )
            ),
        )

    if not hide_player:
        draw_player_consumable_status(view_surface, game_state.player, player_effect_position, current_time, player_ward_bounds)
    draw_consumable_effects(context, game_state, assets, current_time, player_effect_position, player_ward_bounds)

    draw_trial_layer(context, "front")
    draw_piercing_layer(context, "front")

    foreground_occlusion = None
    if floor.tile_layers and tile_assets.get("tmx_tiles"):
        foreground_occlusion = draw_fading_foreground_layers(
            view_surface,
            floor,
            tile_assets,
            layer_names_by_prefix(
                floor,
                "WallsFront",
                "DecorFront",
                "Gate",
            ),
            first_column,
            first_row,
            last_column,
            last_row,
            camera_x,
            camera_y,
            player_sprite,
            player_position,
        )
    from acts.act_three.presentation.penitent_gate import draw_draft, draw_overlay
    from acts.act_three.hidden_passages.presentation import draw_wall_marks

    draw_overlay(context)
    draw_wall_marks(context, current_time)
    torch_layer_names = layer_names_by_prefix(floor, "Torches")
    torch_layers = [
        floor.tile_layers[name] for name in torch_layer_names
    ]
    legacy_torches = [
        (column, row)
        for column, row in floor.torches
        if not any(
            0 <= row < len(layer)
            and 0 <= column < len(layer[row])
            and layer[row][column] & 0x0FFFFFFF
            for layer in torch_layers
        )
    ]
    for column, row in legacy_torches:
        view_surface.blit(
            assets["torch_base"],
            _view_position(
                column,
                row,
                camera_x,
                camera_y,
            ),
        )
    draw_tile_layers(
        view_surface,
        floor,
        tile_assets,
        torch_layer_names,
        first_column,
        first_row,
        last_column,
        last_row,
        camera_x,
        camera_y,
        current_time,
    )
    draw_act_three_lighting(
        view_surface,
        floor.torches,
        floor.barriers,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    from acts.act_three.presentation.enemies.penitent_effects import draw_strikes, draw_telegraphs
    draw_lit_atmosphere(
        view_surface,
        floor.torches,
        camera_x,
        camera_y,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    for torch_index, (column, row) in enumerate(floor.torches):
        if (column, row) not in legacy_torches:
            continue
        draw_torch_flame(
            view_surface,
            assets,
            _view_position(
                column,
                row,
                camera_x,
                camera_y,
            ),
            current_time,
            torch_index,
        )
    draw_trial_lighting(context)
    draw_urn_effect(context, game_state, assets, current_time)
    from acts.act_three.presentation.rune_trial import draw_rune_trial

    draw_rune_trial(context, current_time)
    visibility_position = (
        _view_position(
            floor.player_column,
            floor.player_row,
            camera_x,
            camera_y,
        )
        if game_state.player.act_three.mining is not None
        else player_position
    )
    from acts.act_three.trials.summoner import focus_cell

    trial_focus = focus_cell(floor.summoner_trial, current_time)
    if trial_focus is not None:
        visibility_position = _view_position(trial_focus[0], trial_focus[1], camera_x, camera_y)
    from acts.act_three.enemies.lantern_warden.encounter import camera_focus

    lantern_focus = camera_focus(floor, current_time)
    if lantern_focus is not None:
        visibility_position = _view_position(lantern_focus[0], lantern_focus[1], camera_x, camera_y)
    from acts.act_three.hidden_passages.runtime import focus_cell as passage_focus_cell

    passage_focus = passage_focus_cell(game_state)
    if passage_focus is not None:
        visibility_position = _view_position(passage_focus[0], passage_focus[1], camera_x, camera_y)
    draw_enemy_silhouettes(context, foreground_occlusion, current_time)
    from acts.act_three.presentation.enemies.armored import draw_armored_world_effects

    draw_armored_world_effects(context, current_time)
    from acts.act_three.presentation.enemies.brute_aftershocks import draw_aftershock_eruptions

    draw_aftershock_eruptions(context, current_time)
    draw_blood_sprays(context, game_state, current_time, hide_player=hide_player)
    draw_enemy_attack_directions(context, current_time)
    draw_telegraphs(context, current_time)
    draw_strikes(context, assets, current_time)
    _draw_fog_of_war(
        view_surface,
        floor,
        camera_x,
        camera_y,
        visibility_position,
    )
    draw_act_three_color_grading(
        view_surface,
        floor.torches,
        camera_x,
        camera_y,
        ACT_THREE_TILE_SIZE,
    )
    draw_draft(context, current_time)

    from acts.act_three.presentation.bosses.confessor.effects import draw_storm

    draw_storm(context, current_time)
    draw_trial_detection(context)
    draw_trial_seal_effects(context)
    draw_piercing_overlay(context)
    draw_crushing_overlay(context)
    from acts.act_three.presentation.trials.paladin import draw_overlay as draw_shield_overlay

    draw_shield_overlay(context)
    from acts.act_three.presentation.trials.warlock_effects import draw_body_rite

    draw_body_rite(context, current_time)
    from acts.act_three.presentation.trials.summoner import draw_overlay as draw_summoner_overlay

    draw_summoner_overlay(context, game_state, current_time)

    if player_subclass == "assassin":
        from acts.act_three.presentation.assassin.spree_impacts import draw_spree_feedback

        draw_spree_feedback(
            view_surface, game_state.player, current_time,
            camera_x, camera_y, fonts["sidebar_numbers"],
        )
        draw_shadow_reflex_feedback(
            view_surface,
            game_state.player,
            current_time,
            camera_x,
            camera_y,
            fonts["sidebar_numbers"],
        )

    draw_wait_feedback(
        view_surface,
        game_state,
        player_position,
        player_sprite,
        current_time,
    )

    draw_level_up_foreground(
        view_surface, game_state.player, player_effect_position,
        current_time, fonts["hud_level"], assets,
    )
    from acts.act_three.revisit.presentation import draw_effects as draw_revisit_effects

    draw_revisit_effects(context, current_time)

    _draw_player_hit_vignette(
        view_surface,
        game_state.player,
        current_time,
    )

    from acts.act_three.secrets.presentation import draw_secret_room_cover

    draw_secret_room_cover(context)
    draw_enemy_health_overlays(context)
    viewport = pygame.Rect(
        ACT_THREE_VIEW_X,
        ACT_THREE_VIEW_Y,
        ACT_THREE_VIEW_WIDTH,
        ACT_THREE_VIEW_HEIGHT,
    )

    screen.blit(view_surface, viewport)
    from acts.act_three.presentation.enemies.penitent_blade import draw_boss_health

    draw_boss_health(screen, floor, fonts["text"])
    return (camera_x, camera_y), player_position
