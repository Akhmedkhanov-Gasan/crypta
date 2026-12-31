import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import pygame

from acts.act_three.presentation.assassin import (
    killing_spree_camera_position,
)
from acts.act_three.presentation.berserker import (
    last_rage_camera_offset,
    rending_spin_world_position,
)
from acts.act_three.presentation.camera import (
    act_three_world_view_size,
    update_act_three_camera,
)
from acts.act_three.presentation.combat_effects import (
    _player_death_camera_offset,
    _player_hit_camera_offset,
)
from acts.act_three.presentation.player_locomotion import (
    sample_player_locomotion,
)
from acts.act_three.presentation.view import (
    _camera_position,
    _get_act_three_visibility,
)
from acts.act_three.settings import (
    ASSASSIN_SHADOW_STEP_DURATION_MS,
    BERSERKER_LAST_RAGE_ANIMATION_MS,
)
from acts.act_three.presentation.paladin.shield_charge import (
    shield_charge_camera_offset,
)
from presentation.layout import ACT_THREE_TILE_SIZE


@dataclass(frozen=True, slots=True)
class WorldRenderContext:
    floor: Any
    view_surface: pygame.Surface
    view_width: int
    view_height: int
    camera_x: int
    camera_y: int
    first_column: int
    first_row: int
    last_column: int
    last_row: int
    tile_assets: dict
    locomotion_pose: Any
    teleport_origin: Any
    transition_started_at: int
    enemy_overlays: list = field(default_factory=list)


@lru_cache(maxsize=2)
def _world_buffer(size):
    return pygame.Surface(size)


def create_world_render_context(
    game_state,
    assets,
    current_time,
):
    floor = game_state.floor
    dungeon_map = floor.map

    locomotion_pose = sample_player_locomotion(
        game_state.player,
        floor,
        current_time,
        ACT_THREE_TILE_SIZE,
    )
    spin_position = rending_spin_world_position(
        game_state.player, current_time, ACT_THREE_TILE_SIZE,
    )
    camera_player_position = (
        spin_position if spin_position is not None else locomotion_pose.position
    )

    killing_spree_camera = killing_spree_camera_position(
        game_state.player,
        floor,
        current_time,
    )
    if killing_spree_camera is not None:
        camera_player_position = killing_spree_camera

    from acts.act_three.trials.summoner import focus_cell

    trial_focus = focus_cell(floor.summoner_trial, current_time)
    if trial_focus is not None:
        camera_player_position = trial_focus[0] * ACT_THREE_TILE_SIZE, trial_focus[1] * ACT_THREE_TILE_SIZE
    from acts.act_three.enemies.lantern_warden.encounter import camera_focus

    lantern_focus = camera_focus(floor, current_time)
    if lantern_focus is not None:
        camera_player_position = tuple(value * ACT_THREE_TILE_SIZE for value in lantern_focus)

    encounter = floor.confessor_encounter
    from acts.act_three.hidden_passages.runtime import focus_cell as passage_focus_cell

    passage_focus = passage_focus_cell(game_state)
    if passage_focus is not None:
        camera_player_position = tuple(value * ACT_THREE_TILE_SIZE for value in passage_focus)
    confessor_cinematic = encounter is not None and encounter["scene"] is not None
    if confessor_cinematic:
        from acts.act_three.presentation.bosses.confessor.cinematics import camera_focus as confessor_focus

        focus = confessor_focus(encounter)
        camera_player_position = focus[0] * ACT_THREE_TILE_SIZE, focus[1] * ACT_THREE_TILE_SIZE
    gate = floor.penitent_gate
    penitent_dialogue = gate and gate.get("phase") in ("turn", "intro", "kneel", "vow", "rise", "draw", "throw", "farewell", "dying")
    if penitent_dialogue:
        boss = next((enemy for enemy in floor.enemies if enemy.type == "the_penitent_blade"), None)
        if boss is not None:
            camera_player_position = (
                (floor.player_column + boss.column) * ACT_THREE_TILE_SIZE / 2,
                (floor.player_row + boss.row) * ACT_THREE_TILE_SIZE / 2,
            )

    update_act_three_camera(
        floor,
        current_time,
        player_position=camera_player_position,
        cinematic=killing_spree_camera is not None or trial_focus is not None or lantern_focus is not None or confessor_cinematic or passage_focus is not None or bool(penitent_dialogue),
    )
    _get_act_three_visibility(floor)
    if passage_focus is not None:
        center = round(passage_focus[0]), round(passage_focus[1])
        highlighted = {(x, y) for y in range(max(0, center[1] - 2), min(len(floor.map), center[1] + 3))
                       for x in range(max(0, center[0] - 2), min(len(floor.map[y]), center[0] + 3))}
        floor.visible_cells.update(highlighted)
        floor.explored_cells.update(highlighted)

    view_size = act_three_world_view_size(floor)
    view_width, view_height = view_size
    view_surface = _world_buffer(view_size)
    view_surface.fill((0, 0, 0))

    camera_x, camera_y = _camera_position(floor)
    from acts.act_three.presentation.bosses.confessor.cinematics import camera_shake as confessor_shake

    confessor_x, confessor_y = confessor_shake(floor, current_time)
    camera_x += confessor_x
    camera_y += confessor_y
    from acts.act_three.presentation.enemies.penitent_blade import camera_shake as penitent_shake

    penitent_x, penitent_y = penitent_shake(floor, current_time)
    camera_x += penitent_x
    camera_y += penitent_y
    from acts.act_three.presentation.urn_effects import urn_camera_shake

    urn_shake_x, urn_shake_y = urn_camera_shake(floor, current_time)
    camera_x += urn_shake_x
    camera_y += urn_shake_y
    teleport_origin = game_state.player.teleport_camera_origin
    transition_started_at = (
        game_state.player.teleport_transition_started_at
    )

    if teleport_origin is not None and transition_started_at:
        transition_elapsed = current_time - transition_started_at
        if transition_elapsed < ASSASSIN_SHADOW_STEP_DURATION_MS:
            transition_progress = (
                transition_elapsed
                / ASSASSIN_SHADOW_STEP_DURATION_MS
            )
            transition_progress = (
                transition_progress
                * transition_progress
                * (3 - 2 * transition_progress)
            )
            start_camera = _camera_position(
                floor,
                teleport_origin,
            )
            camera_x = round(
                start_camera[0]
                + (
                    camera_x
                    - start_camera[0]
                )
                * transition_progress
            )
            camera_y = round(
                start_camera[1]
                + (
                    camera_y
                    - start_camera[1]
                )
                * transition_progress
            )

    from acts.act_three.presentation.enemies.lantern_warden.encounter import camera_shake

    shake_x, shake_y = camera_shake(floor, current_time)
    camera_x += shake_x
    camera_y += shake_y

    hit_camera_x, hit_camera_y = _player_hit_camera_offset(
        game_state.player,
        current_time,
    )
    death_camera_x, death_camera_y = _player_death_camera_offset(
        game_state.player,
        current_time,
    )
    shield_charge_camera_x, shield_charge_camera_y = (
        shield_charge_camera_offset(
            (
                current_time
                - game_state.player.paladin_shield_charge_started_at
            )
        )
    )
    last_rage_camera_x, last_rage_camera_y = (
        last_rage_camera_offset(
            (
                current_time
                - game_state.player.berserker_last_rage_started_at
            ),
            BERSERKER_LAST_RAGE_ANIMATION_MS,
        )
    )

    camera_x += (
        hit_camera_x
        + death_camera_x
        + shield_charge_camera_x
        + last_rage_camera_x
    )
    camera_y += (
        hit_camera_y
        + death_camera_y
        + shield_charge_camera_y
        + last_rage_camera_y
    )

    first_column = max(
        0,
        camera_x // ACT_THREE_TILE_SIZE,
    )
    first_row = max(
        0,
        camera_y // ACT_THREE_TILE_SIZE,
    )
    last_column = min(
        len(dungeon_map[0]),
        math.ceil(
            (camera_x + view_width)
            / ACT_THREE_TILE_SIZE
        ),
    )
    last_row = min(
        len(dungeon_map),
        math.ceil(
            (camera_y + view_height)
            / ACT_THREE_TILE_SIZE
        ),
    )

    tile_assets = assets
    floor_tiles = assets.get(
        "tmx_tiles_by_floor",
        {},
    ).get(game_state.floor_index)

    if floor_tiles is not None:
        tile_assets = {
            **assets,
            "tmx_tiles": floor_tiles,
            "tmx_animations": assets.get(
                "tmx_animations_by_floor", {}
            ).get(game_state.floor_index, {}),
        }

    return WorldRenderContext(
        floor=floor,
        view_surface=view_surface,
        view_width=view_width,
        view_height=view_height,
        camera_x=camera_x,
        camera_y=camera_y,
        first_column=first_column,
        first_row=first_row,
        last_column=last_column,
        last_row=last_row,
        tile_assets=tile_assets,
        locomotion_pose=locomotion_pose,
        teleport_origin=teleport_origin,
        transition_started_at=transition_started_at,
    )
