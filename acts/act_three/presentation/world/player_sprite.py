from acts.act_three.abilities.summoner_runes import familiar_is_away
from collections import ChainMap
from acts.act_three.rune_master.definitions import DEVASTATION_ANIMATION_MS

from acts.act_three.presentation.animation import (
    _idle_frame,
    _stable_text_seed,
)
from acts.act_three.mining.presentation import mining_sprite
from acts.act_three.presentation.paladin.animation import (
    paladin_death_frame,
    paladin_idle_frame,
)
from acts.act_three.presentation.summoner.animation import (
    SUMMONER_ATTACK_DURATION_MS,
    SUMMONER_DEATH_FRAME_DURATION_MS,
    SUMMONER_FRAME_COUNT,
    summoner_familiar_cast_sprite,
    summoner_idle_frame,
)
from acts.act_three.presentation.paladin.block import (
    paladin_block_sprite,
)
from acts.act_three.presentation.paladin.shield_charge import (
    shield_charge_sprite,
)
from acts.act_three.presentation.archer.animation import (
    ARCHER_DEATH_FRAME_DURATION_MS,
    ARCHER_FRAME_COUNT,
    archer_hurt_sprite,
)
from acts.act_three.presentation.paladin.sacred_ground import (
    paladin_sacred_ground_sprite,
)
from acts.act_three.presentation.warlock import (
    warlock_curse_sprite,
    warlock_demon_idle_sprite,
    warlock_demon_transition_sprite,
)
from acts.act_three.presentation.berserker import (
    crushing_leap_frame,
    last_rage_frame,
)
from acts.act_three.presentation.combat_effects import (
    _PLAYER_HIT_SPRITE_DURATION_MS,
    _animated_player_death_frame,
    _assassin_death_frame,
    _berserker_death_frame,
    _player_death_frame,
    _warlock_death_frame,
)
from acts.act_three.presentation.player_locomotion import (
    locomotion_sprite,
)
from acts.act_three.presentation.player_motion import (
    assassin_attack_direction,
    assassin_attack_frame,
    assassin_hurt_direction,
    assassin_hurt_frame,
    assassin_idle_frame,
    assassin_shadow_step_direction,
    assassin_walk_direction,
    berserker_hurt_frame,
    berserker_idle_frame,
    warlock_hurt_frame,
    warlock_idle_frame,
)
from acts.act_three.settings import (
    BERSERKER_RENDING_SPIN_ANIMATION_MS,
    BERSERKER_LAST_RAGE_ANIMATION_MS,
)
from acts.act_three.presentation.archer.projectile import (
    PIERCING_TOTAL_MS,
    PIERCING_WINDUP_MS,
    PIERCING_TRAVEL_MS,
)


def select_player_sprite(
    context,
    player_state,
    player,
    assets,
    current_time,
    attack_frame_duration,
):
    trial = context.floor.summoner_trial
    if player_state.subclass == "summoner" and (familiar_is_away(player) or (trial is not None and trial["active"])):
        aliases = {key.replace("player_summoner_no_familiar_", "player_summoner_"): value for key, value in assets.items() if key.startswith("player_summoner_no_familiar_")}
        assets = ChainMap(aliases, assets)
    if player_state.death_elapsed is not None:
        return (
            _death_sprite(
                player_state.subclass,
                player,
                assets,
                current_time,
            ),
            False,
        )

    active_mining_sprite = mining_sprite(player, assets, current_time)
    if active_mining_sprite is not None:
        return active_mining_sprite, False

    sacred_ground_sprite = paladin_sacred_ground_sprite(
        player,
        assets,
        current_time,
    )
    if sacred_ground_sprite is not None:
        return sacred_ground_sprite, False

    block_sprite = paladin_block_sprite(
        player,
        assets,
        current_time,
    )
    if block_sprite is not None:
        return block_sprite, False

    if player_state.berserker_spin_active:
        direction = "left" if player.facing_direction[0] < 0 else "right"
        elapsed = player_state.berserker_leap_elapsed
        extra_spin = elapsed >= BERSERKER_RENDING_SPIN_ANIMATION_MS
        frame = crushing_leap_frame(
            elapsed - BERSERKER_RENDING_SPIN_ANIMATION_MS if extra_spin else elapsed,
            DEVASTATION_ANIMATION_MS if extra_spin else BERSERKER_RENDING_SPIN_ANIMATION_MS,
        )
        return (
            assets[
                "player_berserker_crushing_leap_"
                f"{direction}_{frame}"
            ],
            False,
        )

    if player_state.hurt_sprite_active:
        return (
            _hurt_sprite(
                player_state.subclass,
                player,
                assets,
                current_time,
            ),
            False,
        )

    if player_state.subclass == "summoner":
        familiar_cast_sprite = summoner_familiar_cast_sprite(
            assets,
            player,
            (
                context.floor.player_column,
                context.floor.player_row,
            ),
            current_time,
        )
        if familiar_cast_sprite is not None:
            return familiar_cast_sprite, False

    if player_state.last_rage_activation_active:
        direction = assassin_walk_direction(player.facing_direction)
        frame = last_rage_frame(
            player_state.last_rage_elapsed,
            BERSERKER_LAST_RAGE_ANIMATION_MS,
        )
        return (
            assets[
                f"player_berserker_last_rage_{direction}_{frame}"
            ],
            False,
        )

    if player_state.shadow_step_active:
        direction = assassin_shadow_step_direction(
            context.teleport_origin,
            (
                context.floor.player_column,
                context.floor.player_row,
            ),
        )
        return (
            assets[
                "player_assassin_shadow_step_"
                f"{direction}_{player_state.shadow_step_frame}"
            ],
            False,
        )

    if player_state.shield_charge_active:
        return (
            shield_charge_sprite(
                player_state,
                context.floor,
                assets,
                player.facing_direction,
            ),
            False,
        )

    if player_state.leap_active:
        return assets["player_archer_leap"], False

    demon_transition_sprite = (
        warlock_demon_transition_sprite(
            player,
            assets,
            current_time,
        )
    )
    if demon_transition_sprite is not None:
        return demon_transition_sprite, False

    curse_sprite = warlock_curse_sprite(
        player,
        assets,
        current_time,
    )
    if curse_sprite is not None:
        return curse_sprite, False
    piercing_elapsed = (
        current_time
        - player.archer_piercing_effect_started_at
    )
    if (
        player_state.subclass == "archer"
        and player.archer_piercing_effect_target is not None
        and 0 <= piercing_elapsed < PIERCING_TOTAL_MS
    ):
        direction = assassin_walk_direction(
            player.facing_direction
        )
        if piercing_elapsed < PIERCING_WINDUP_MS:
            frame = 3
        else:
            release_elapsed = (
                piercing_elapsed - PIERCING_WINDUP_MS
            )
            frame = min(
                7,
                release_elapsed * 8 // PIERCING_TRAVEL_MS,
            )
        return (
            assets[f"player_archer_attack_{direction}_{frame}"],
            False,
        )

    if (
        player_state.subclass == "summoner"
        and not context.locomotion_pose.active
        and 0
        <= player_state.attack_elapsed
        < SUMMONER_ATTACK_DURATION_MS
    ):
        return (
            _attack_sprite(
                player_state.subclass,
                player,
                assets,
                player_state.attack_elapsed,
                SUMMONER_ATTACK_DURATION_MS,
            ),
            False,
        )

    if (
        0 <= player_state.attack_elapsed < attack_frame_duration
        and not context.locomotion_pose.active
    ):
        return (
            _attack_sprite(
                player_state.subclass,
                player,
                assets,
                player_state.attack_elapsed,
                attack_frame_duration,
            ),
            False,
        )

    if (
        player_state.subclass == "archer"
        and (
            player.archer_basic_aiming
            or player.archer_piercing_aiming
        )
    ):
        direction = assassin_walk_direction(
            player.facing_direction
        )
        target = player.archer_basic_aim_target
        if target is not None:
            dx = target[0] - context.floor.player_column
            dy = target[1] - context.floor.player_row
            if abs(dx) >= abs(dy):
                direction = "right" if dx > 0 else "left"
            else:
                direction = "down" if dy > 0 else "up"

        return (
            assets[f"player_archer_attack_{direction}_3"],
            False,
        )

    if context.locomotion_pose.active:
        return (
            locomotion_sprite(
                assets,
                player,
                context.locomotion_pose,
            ),
            True,
        )

    return (
        _idle_sprite(
            player_state.subclass,
            player,
            context.floor.visual_seed,
            assets,
            current_time,
        ),
        False,
    )


def _death_sprite(
    player_subclass,
    player,
    assets,
    current_time,
):
    if player_subclass == "assassin":
        death_frame = _assassin_death_frame(player, current_time)
    elif player_subclass == "archer":
        death_frame = _animated_player_death_frame(
            player,
            current_time,
            ARCHER_FRAME_COUNT,
            ARCHER_DEATH_FRAME_DURATION_MS,
        )
    elif player_subclass == "berserker":
        death_frame = _berserker_death_frame(player, current_time)
    elif player_subclass == "paladin":
        death_frame = paladin_death_frame(player, current_time)
    elif player_subclass == "summoner":
        death_frame = _animated_player_death_frame(
            player,
            current_time,
            SUMMONER_FRAME_COUNT,
            SUMMONER_DEATH_FRAME_DURATION_MS,
        )
    elif player_subclass == "warlock":
        death_frame = _warlock_death_frame(player, current_time)
    else:
        death_frame = _player_death_frame(player, current_time)

    if death_frame is None:
        if player_subclass == "summoner":
            direction = assassin_hurt_direction(
                player.facing_direction
            )
            return assets[
                f"player_summoner_hurt_{direction}_0"
            ]

        if (
            player_subclass == "warlock"
            and player.warlock_demon_form_active
        ):
            direction = assassin_hurt_direction(
                player.facing_direction
            )
            return assets[
                f"player_warlock_demon_hurt_{direction}_0"
            ]
        if player_subclass == "archer":
            return archer_hurt_sprite(assets, player)
        if player_subclass in ("berserker", "warlock", "paladin"):
            direction = assassin_hurt_direction(
                player.facing_direction
            )
            return assets[
                f"player_{player_subclass}_hurt_{direction}_0"
            ]

        return assets[f"player_{player_subclass}_hurt"]

    if player_subclass in (
        "archer",
        "berserker",
        "paladin",
        "summoner",
    ):
        direction = assassin_hurt_direction(
            player.facing_direction
        )
        return assets[
            f"player_{player_subclass}_death_{direction}_{death_frame}"
        ]

    if (
        player_subclass == "warlock"
        and player.warlock_demon_form_active
    ):
        direction = assassin_hurt_direction(
            player.facing_direction
        )
        return assets[
            (
                "player_warlock_demon_death_"
                f"{direction}_{death_frame}"
            )
        ]

    return assets[
        f"player_{player_subclass}_death_{death_frame}"
    ]


def _hurt_sprite(
    player_subclass,
    player,
    assets,
    current_time,
):
    if player_subclass in ("berserker", "paladin"):
        elapsed = current_time - player.hit_animation_started_at
        direction = assassin_hurt_direction(player.facing_direction)
        frame = berserker_hurt_frame(
            elapsed,
            _PLAYER_HIT_SPRITE_DURATION_MS,
        )
        return assets[
            f"player_{player_subclass}_hurt_{direction}_{frame}"
        ]

    if player_subclass == "assassin":
        elapsed = current_time - player.hit_animation_started_at
        direction = assassin_hurt_direction(player.facing_direction)
        frame = assassin_hurt_frame(
            elapsed,
            _PLAYER_HIT_SPRITE_DURATION_MS,
            direction,
        )
        return assets[
            f"player_assassin_hurt_{direction}_{frame}"
        ]

    if player_subclass == "archer":
        elapsed = current_time - player.hit_animation_started_at
        frame = berserker_hurt_frame(
            elapsed,
            _PLAYER_HIT_SPRITE_DURATION_MS,
        )
        return archer_hurt_sprite(assets, player, frame)

    if player_subclass == "warlock":
        elapsed = current_time - player.hit_animation_started_at
        direction = assassin_hurt_direction(
            player.facing_direction
        )
        frame = warlock_hurt_frame(
            elapsed,
            _PLAYER_HIT_SPRITE_DURATION_MS,
        )

        if player.warlock_demon_form_active:
            return assets[
                (
                    "player_warlock_demon_hurt_"
                    f"{direction}_{frame}"
                )
            ]

        return assets[
            f"player_warlock_hurt_{direction}_{frame}"
        ]

    elapsed = current_time - player.hit_animation_started_at
    direction = assassin_hurt_direction(
        player.facing_direction
    )
    frame = berserker_hurt_frame(
        elapsed,
        _PLAYER_HIT_SPRITE_DURATION_MS,
    )

    if familiar_is_away(player):
        return assets[
            (
                "player_summoner_no_familiar_hurt_"
                f"{direction}_{frame}"
            )
        ]

    return assets[
        f"player_summoner_hurt_{direction}_{frame}"
    ]


def _attack_sprite(
    player_subclass,
    player,
    assets,
    attack_elapsed,
    attack_frame_duration,
):
    if player_subclass in (
        "archer",
        "assassin",
        "berserker",
        "warlock",
        "paladin",
    ):
        direction = assassin_attack_direction(
            player.facing_direction
        )
        frame = assassin_attack_frame(
            attack_elapsed,
            attack_frame_duration,
        )

        if (
            player_subclass == "warlock"
            and player.warlock_demon_form_active
        ):
            return assets[
                (
                    "player_warlock_demon_attack_"
                    f"{direction}_{frame}"
                )
            ]

        return assets[
            f"player_{player_subclass}_attack_{direction}_{frame}"
        ]

    if player_subclass == "summoner":
        direction = assassin_attack_direction(
            player.facing_direction
        )
        frame = assassin_attack_frame(
            attack_elapsed,
            attack_frame_duration,
        )

        if familiar_is_away(player):
            return assets[
                (
                    "player_summoner_no_familiar_attack_"
                    f"{direction}_{frame}"
                )
            ]

        return assets[
            (
                "player_summoner_attack_"
                f"{direction}_{frame}"
            )
        ]

    return assets[f"player_{player_subclass}_attack"]


def _idle_sprite(
    player_subclass,
    player,
    visual_seed,
    assets,
    current_time,
):
    if player_subclass == "paladin":
        direction = assassin_walk_direction(
            player.facing_direction
        )
        frame = paladin_idle_frame(current_time)
        return assets[
            f"player_paladin_idle_{direction}_{frame}"
        ]

    if (
        player_subclass == "summoner"
        and not familiar_is_away(player)
    ):
        direction = assassin_walk_direction(
            player.facing_direction
        )
        frame = summoner_idle_frame(current_time)
        return assets[
            f"player_summoner_idle_{direction}_{frame}"
        ]

    if player_subclass in ("archer", "assassin"):
        player_frame = assassin_idle_frame(current_time)
    elif player_subclass == "berserker":
        player_frame = berserker_idle_frame(current_time)
    else:
        player_frame = _idle_frame(
            current_time,
            visual_seed
            ^ _stable_text_seed(f"player:{player_subclass}"),
        )
    if player_subclass == "archer":
        direction = assassin_walk_direction(player.facing_direction)
        return assets[
            f"player_archer_idle_{direction}_{player_frame}"
        ]
    if player_subclass in ("assassin", "berserker"):
        direction = assassin_walk_direction(player.facing_direction)
        if player_subclass == "berserker" and direction == "down":
            return assets[
                f"player_{player_subclass}_idle_{player_frame}"
            ]
        return assets[
            f"player_{player_subclass}_idle_{direction}_{player_frame}"
        ]

    if player_subclass == "warlock":
        if player.warlock_demon_form_active:
            return warlock_demon_idle_sprite(
                player,
                assets,
                current_time,
            )

        direction = assassin_walk_direction(player.facing_direction)
        frame = warlock_idle_frame(current_time)
        return assets[
            f"player_warlock_idle_{direction}_{frame}"
        ]

    if (
        player_subclass == "summoner"
        and familiar_is_away(player)
    ):
        direction = assassin_walk_direction(
            player.facing_direction
        )
        frame = summoner_idle_frame(current_time)
        return assets[
            (
                "player_summoner_no_familiar_idle_"
                f"{direction}_{frame}"
            )
        ]

    return assets[f"player_{player_subclass}_idle_{player_frame}"]
