import pygame

from acts.act_three.presentation.player_motion import (
    assassin_shadow_step_direction,
)
from acts.act_three.presentation.view import (
    _view_position,
)
from acts.act_three.settings import (
    ASSASSIN_ULTIMATE_CAMERA_TRAVEL_RATIO,
    ASSASSIN_ULTIMATE_OUTRO_MS,
    ASSASSIN_ULTIMATE_PRELUDE_MS,
    ASSASSIN_ULTIMATE_STEP_MS,
)
from acts.act_three.presentation.status_effects import (
    _draw_assassin_invisibility_effect,
)
from presentation.layout import ACT_THREE_TILE_SIZE


def _selected_enemies(
    floor,
    target_names,
):
    enemies_by_name = {
        enemy.name: enemy
        for enemy in floor.enemies
    }

    return [
        enemies_by_name[target_name]
        for target_name in target_names
        if target_name in enemies_by_name
    ]


def _smooth_progress(progress):
    progress = max(0.0, min(1.0, progress))
    return progress * progress * (3 - 2 * progress)


def _ultimate_elapsed(
    player,
    current_time,
):
    return max(
        0,
        current_time
        - player.ultimate_animation_started_at,
    )


def _strike_elapsed(
    player,
    current_time,
):
    return (
        _ultimate_elapsed(player, current_time)
        - ASSASSIN_ULTIMATE_PRELUDE_MS
    )


def _strike_duration(
    target_count,
):
    return target_count * ASSASSIN_ULTIMATE_STEP_MS


def _outro_started_at(
    target_count,
):
    return (
        ASSASSIN_ULTIMATE_PRELUDE_MS
        + _strike_duration(target_count)
    )


def killing_spree_camera_position(
    player,
    floor,
    current_time,
):
    if (
        not player.ultimate_animation_active
        or player.ultimate_origin is None
    ):
        return None

    targets = _selected_enemies(
        floor,
        player.ultimate_targets,
    )
    if not targets:
        return None

    elapsed = _ultimate_elapsed(
        player,
        current_time,
    )
    origin_column, origin_row = player.ultimate_origin

    if elapsed < ASSASSIN_ULTIMATE_PRELUDE_MS:
        focus_column = origin_column
        focus_row = origin_row
    elif elapsed < _outro_started_at(len(targets)):
        strikes_elapsed = (
            elapsed - ASSASSIN_ULTIMATE_PRELUDE_MS
        )
        target_index = min(
            len(targets) - 1,
            strikes_elapsed
            // ASSASSIN_ULTIMATE_STEP_MS,
        )
        step_elapsed = (
            strikes_elapsed
            % ASSASSIN_ULTIMATE_STEP_MS
        )
        destination = targets[target_index]

        if target_index == 0:
            start_column = origin_column
            start_row = origin_row
        else:
            previous_target = targets[target_index - 1]
            start_column = previous_target.column
            start_row = previous_target.row

        travel_duration = (
            ASSASSIN_ULTIMATE_STEP_MS
            * ASSASSIN_ULTIMATE_CAMERA_TRAVEL_RATIO
        )
        travel_progress = _smooth_progress(
            step_elapsed / travel_duration
        )
        focus_column = (
            start_column
            + (
                destination.column
                - start_column
            )
            * travel_progress
        )
        focus_row = (
            start_row
            + (
                destination.row
                - start_row
            )
            * travel_progress
        )
    else:
        last_target = targets[-1]
        outro_elapsed = (
            elapsed - _outro_started_at(len(targets))
        )
        return_progress = _smooth_progress(
            outro_elapsed
            / (ASSASSIN_ULTIMATE_OUTRO_MS * 0.72)
        )
        focus_column = (
            last_target.column
            + (
                origin_column
                - last_target.column
            )
            * return_progress
        )
        focus_row = (
            last_target.row
            + (
                origin_row
                - last_target.row
            )
            * return_progress
        )

    return (
        round(focus_column * ACT_THREE_TILE_SIZE),
        round(focus_row * ACT_THREE_TILE_SIZE),
    )


def killing_spree_player_sprite(
    player,
    floor,
    assets,
    current_time,
):
    if (
        not player.ultimate_animation_active
        or player.ultimate_origin is None
    ):
        return None

    targets = _selected_enemies(
        floor,
        player.ultimate_targets,
    )
    if not targets:
        return None

    elapsed = _ultimate_elapsed(
        player,
        current_time,
    )
    origin = player.ultimate_origin
    first_target = (
        targets[0].column,
        targets[0].row,
    )
    outro_start = _outro_started_at(
        len(targets)
    )

    if elapsed < ASSASSIN_ULTIMATE_PRELUDE_MS:
        progress = (
            elapsed
            / ASSASSIN_ULTIMATE_PRELUDE_MS
        )
        frame_index = min(
            3,
            int(progress * 4),
        )
        direction = assassin_shadow_step_direction(
            origin,
            first_target,
        )
        return assets[
            (
                "player_assassin_shadow_step_"
                f"{direction}_{frame_index}"
            )
        ]

    if elapsed >= outro_start:
        last_target = (
            targets[-1].column,
            targets[-1].row,
        )
        progress = min(
            1.0,
            (
                elapsed - outro_start
            )
            / ASSASSIN_ULTIMATE_OUTRO_MS,
        )
        frame_index = 4 + min(
            3,
            int(progress * 4),
        )
        direction = assassin_shadow_step_direction(
            last_target,
            origin,
        )
        return assets[
            (
                "player_assassin_shadow_step_"
                f"{direction}_{frame_index}"
            )
        ]

    hidden_sprite = pygame.Surface(
        (
            ACT_THREE_TILE_SIZE,
            ACT_THREE_TILE_SIZE,
        ),
        pygame.SRCALPHA,
    )
    return hidden_sprite






def draw_killing_spree_target_marks(surface, player, floor, camera_x, camera_y):
    from acts.act_three.presentation.assassin.spree_targeting import draw_rune_spree_targets

    draw_rune_spree_targets(surface, player, floor, camera_x, camera_y, pygame.time.get_ticks())


def draw_killing_spree_effects(
    surface,
    player,
    floor,
    assets,
    current_time,
    camera_x,
    camera_y,
):
    if not player.ultimate_animation_active:
        return

    targets = _selected_enemies(
        floor,
        player.ultimate_targets,
    )
    if not targets:
        return

    elapsed = _ultimate_elapsed(
        player,
        current_time,
    )
    outro_start = _outro_started_at(
        len(targets)
    )

    if elapsed < ASSASSIN_ULTIMATE_PRELUDE_MS:
        darkness_progress = (
            elapsed
            / ASSASSIN_ULTIMATE_PRELUDE_MS
        )
    elif elapsed < outro_start:
        darkness_progress = 1.0
    else:
        darkness_progress = 1.0 - min(
            1.0,
            (
                elapsed - outro_start
            )
            / ASSASSIN_ULTIMATE_OUTRO_MS,
        )

    darkness = pygame.Surface(
        surface.get_size(),
        pygame.SRCALPHA,
    )
    darkness.fill(
        (
            4,
            2,
            7,
            round(108 * darkness_progress),
        )
    )
    surface.blit(darkness, (0, 0))

    strikes_elapsed = _strike_elapsed(
        player,
        current_time,
    )
    if strikes_elapsed < 0:
        return

    completed_steps = min(
        len(targets),
        max(
            0,
            int(
                strikes_elapsed
                // ASSASSIN_ULTIMATE_STEP_MS
            ),
        ),
    )

    for target_index in range(completed_steps):
        target = targets[target_index]
        target_position = _view_position(
            target.column,
            target.row,
            camera_x,
            camera_y,
        )
        variant = (
            player.ultimate_visual_variants[
                target_index
            ]
            if target_index
            < len(player.ultimate_visual_variants)
            else target_index % 4
        )
        afterimage = assets[
            (
                "player_assassin_killing_spree_"
                f"{variant}_1"
            )
        ].copy()
        age = (
            strikes_elapsed
            - (
                target_index + 1
            )
            * ASSASSIN_ULTIMATE_STEP_MS
        )
        afterimage_lifetime = (
            ASSASSIN_ULTIMATE_STEP_MS * 1.65
        )
        afterimage_progress = min(
            1.0,
            max(
                0.0,
                age / afterimage_lifetime,
            ),
        )
        afterimage_alpha = round(
            68
            * (
                1
                - afterimage_progress
            )
            ** 2
        )

        if afterimage_alpha > 0:
            afterimage.fill(
                (28, 0, 7, 0),
                special_flags=pygame.BLEND_RGB_ADD,
            )
            afterimage.set_alpha(
                afterimage_alpha
            )
            surface.blit(
                afterimage,
                (
                    target_position[0]
                    + (
                        -2
                        if variant % 2 == 0
                        else 2
                    ),
                    target_position[1],
                ),
            )

    if strikes_elapsed >= _strike_duration(
        len(targets)
    ):
        return

    target_index = min(
        len(targets) - 1,
        int(
            strikes_elapsed
            // ASSASSIN_ULTIMATE_STEP_MS
        ),
    )
    step_elapsed = (
        strikes_elapsed
        % ASSASSIN_ULTIMATE_STEP_MS
    )
    travel_duration = (
        ASSASSIN_ULTIMATE_STEP_MS
        * ASSASSIN_ULTIMATE_CAMERA_TRAVEL_RATIO
    )

    if step_elapsed < travel_duration:
        return

    action_duration = (
        ASSASSIN_ULTIMATE_STEP_MS
        - travel_duration
    )
    phase_duration = action_duration / 2
    action_elapsed = (
        step_elapsed - travel_duration
    )
    phase_index = (
        0
        if action_elapsed < phase_duration
        else 1
    )
    target = targets[target_index]
    target_position = _view_position(
        target.column,
        target.row,
        camera_x,
        camera_y,
    )
    variant = (
        player.ultimate_visual_variants[
            target_index
        ]
        if target_index
        < len(player.ultimate_visual_variants)
        else target_index % 4
    )

    _draw_assassin_invisibility_effect(
        surface,
        target_position[0],
        target_position[1],
        current_time,
        target_index + variant * 7,
    )

    surface.blit(
        assets[
            (
                "player_assassin_killing_spree_"
                f"{variant}_{phase_index}"
            )
        ],
        target_position,
    )

