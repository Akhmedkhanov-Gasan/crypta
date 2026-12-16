from acts.act_three.presentation.environment_grading import (
    draw_environment_grading,
)
from acts.act_three.presentation.blood.renderer import draw_blood_ground
from acts.act_three.presentation.tile_layers import (
    draw_tile_layer_shadows,
    draw_tile_layers,
    layer_names_by_prefix,
    passage_wall_cells,
)


def draw_world_terrain(context, game_state, current_time, *, hide_player=False):
    floor = context.floor
    tile_assets = context.tile_assets

    if not floor.tile_layers or not tile_assets.get("tmx_tiles"):
        return

    if any(wall["started_at"] >= 0 for wall in floor.secret_walls):
        draw_tile_layers(
            context.view_surface,
            floor,
            tile_assets,
            layer_names_by_prefix(
                floor,
                "secret_room_Ground",
                "secret_room_GroundDetails",
                "secret_room_WallsBack",
                "secret_room_DecorBack",
                "secret_room_WallsFront",
                "secret_walls_front",
            ),
            context.first_column,
            context.first_row,
            context.last_column,
            context.last_row,
            context.camera_x,
            context.camera_y,
            current_time,
        )
    draw_tile_layers(
        context.view_surface,
        floor,
        tile_assets,
        layer_names_by_prefix(
            floor,
            "Ground",
            "GroundDetails",
            "pool_base",
            "pool_water",
        ),
        context.first_column,
        context.first_row,
        context.last_column,
        context.last_row,
        context.camera_x,
        context.camera_y,
    )
    draw_blood_ground(context, game_state, current_time, hide_player=hide_player)
    from acts.act_three.presentation.trials.berserker import draw_layer as draw_crushing_layer

    draw_crushing_layer(context, "ground")
    from acts.act_three.presentation.trials.paladin import draw_ground as draw_shield_ground

    draw_shield_ground(context)
    from acts.act_three.presentation.trials.warlock import draw_ground as draw_curse_ground

    draw_curse_ground(context)
    from acts.act_three.presentation.trials.summoner import draw_ground as draw_summoner_ground

    draw_summoner_ground(context)
    draw_crushing_layer(context, "back")
    draw_crushing_layer(context, "front")
    draw_tile_layers(
        context.view_surface,
        floor,
        tile_assets,
        layer_names_by_prefix(floor, "WallsBack"),
        context.first_column,
        context.first_row,
        context.last_column,
        context.last_row,
        context.camera_x,
        context.camera_y,
    )
    from acts.act_three.secrets.presentation import draw_secret_walls

    draw_secret_walls(context, current_time)
    from acts.act_three.presentation.penitent_gate import draw_panel

    draw_panel(context, current_time)
    passage_cells = passage_wall_cells(floor)
    if passage_cells:
        draw_tile_layers(
            context.view_surface,
            floor,
            tile_assets,
            layer_names_by_prefix(floor, "WallsFront"),
            context.first_column,
            context.first_row,
            context.last_column,
            context.last_row,
            context.camera_x,
            context.camera_y,
            current_time,
            cell_filter=lambda name, column, row: (column, row) in passage_cells,
        )
    draw_tile_layers(
        context.view_surface,
        floor,
        tile_assets,
        layer_names_by_prefix(floor, "DecorBack"),
        context.first_column,
        context.first_row,
        context.last_column,
        context.last_row,
        context.camera_x,
        context.camera_y,
    )
    from acts.act_three.secrets.decor import draw_breaking_decor

    from acts.act_three.hidden_passages.presentation import draw_wall as draw_hidden_passage

    draw_hidden_passage(context, current_time)

    draw_breaking_decor(context, current_time)
    from acts.act_three.secrets.ambient import draw_wall_dust

    draw_wall_dust(context, current_time)
    draw_environment_grading(
        context.view_surface,
        floor,
        context.camera_x,
        context.camera_y,
        context.first_column,
        context.first_row,
        context.last_column,
        context.last_row,
    )
    draw_tile_layer_shadows(
        context.view_surface,
        floor,
        tile_assets,
        layer_names_by_prefix(
            floor,
            "DecorMiddle",
            "Objects",
            "Gate",
        ),
        context.first_column,
        context.first_row,
        context.last_column,
        context.last_row,
        context.camera_x,
        context.camera_y,
    )
    draw_tile_layers(
        context.view_surface,
        floor,
        tile_assets,
        layer_names_by_prefix(
            floor,
            "DecorMiddle",
            "Objects",
        ),
        context.first_column,
        context.first_row,
        context.last_column,
        context.last_row,
        context.camera_x,
        context.camera_y,
    )
