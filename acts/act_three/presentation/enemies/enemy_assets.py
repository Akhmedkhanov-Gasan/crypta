from acts.act_three.presentation.enemies.brute import (
    BRUTE_DIRECTIONS,
)
from acts.act_three.presentation.enemies.directional import (
    DIRECTIONAL_DIRECTIONS,
    DIRECTIONAL_FRAME_COUNT,
)
from acts.act_three.presentation.enemies.lantern_warden import (
    LANTERN_WARDEN_DIRECTIONS,
    LANTERN_WARDEN_FRAME_COUNT,
)
from acts.act_three.presentation.enemies.lantern_warden.soulfire import SOULFIRE_VARIANT_COUNT
from acts.act_three.enemies.mimic.settings import MIMIC_TYPE

def _load_directional_animation(
    assets,
    enemy_directory,
    enemy_type,
    action,
    directions,
    frame_count,
    tile_size,
    image_loader,
):
    action_directory = enemy_directory / action

    for direction in directions:
        direction_directory = (
            action_directory
            / f"{action}_{direction}"
        )

        for frame_index in range(frame_count):
            source_index = frame_index + 1

            assets[
                (
                    f"enemy_{enemy_type}_{action}_"
                    f"{direction}_{frame_index}"
                )
            ] = image_loader(
                direction_directory
                / (
                    f"{action}_{direction}_"
                    f"{source_index:02d}.png"
                ),
                (tile_size, tile_size),
            )


def _load_archer_assets(
    assets,
    enemies_directory,
    tile_size,
    image_loader,
):
    enemy_type = "archer"
    enemy_directory = (
        enemies_directory / enemy_type
    )
    directions = (
        "down",
        "left",
        "right",
        "up",
    )

    for action in (
        "idle",
        "walk",
        "attack",
        "backhop",
        "hurt",
        "death",
    ):
        _load_directional_animation(
            assets,
            enemy_directory,
            enemy_type,
            action,
            directions,
            8,
            tile_size,
            image_loader,
        )

    for frame_index in range(3):
        assets[
            f"enemy_archer_idle_{frame_index}"
        ] = assets[
            f"enemy_archer_idle_down_{frame_index}"
        ]

    for frame_index in range(2):
        assets[
            f"enemy_archer_walk_{frame_index}"
        ] = assets[
            f"enemy_archer_walk_down_{frame_index}"
        ]
        assets[
            f"enemy_archer_death_{frame_index}"
        ] = assets[
            (
                "enemy_archer_death_down_"
                f"{frame_index * 7}"
            )
        ]

    assets["enemy_archer_attack"] = assets[
        "enemy_archer_attack_down_0"
    ]


def _load_brute_assets(
    assets,
    enemies_directory,
    tile_size,
    image_loader,
):
    enemy_type = "brute"
    enemy_directory = (
        enemies_directory / enemy_type
    )
    for action in (
        "idle",
        "walk",
        "attack",
        "hurt",
        "death",
    ):
        _load_directional_animation(
            assets,
            enemy_directory,
            enemy_type,
            action,
            BRUTE_DIRECTIONS,
            8,
            tile_size,
            image_loader,
        )


def _load_goblin_assets(
    assets,
    enemies_directory,
    tile_size,
    image_loader,
):
    enemy_directory = enemies_directory / "goblin"

    for action in (
        "idle",
        "walk",
        "attack",
        "hurt",
        "death",
    ):
        _load_directional_animation(
            assets,
            enemy_directory,
            "goblin",
            action,
            DIRECTIONAL_DIRECTIONS,
            DIRECTIONAL_FRAME_COUNT,
            tile_size,
            image_loader,
        )


def _load_priest_assets(
    assets,
    enemies_directory,
    tile_size,
    image_loader,
):
    enemy_directory = enemies_directory / "priest"

    for action in (
        "idle",
        "walk",
        "cast",
        "hurt",
        "death",
    ):
        _load_directional_animation(
            assets,
            enemy_directory,
            "priest",
            action,
            DIRECTIONAL_DIRECTIONS,
            DIRECTIONAL_FRAME_COUNT,
            tile_size,
            image_loader,
        )


def _load_priest_ghost_assets(
    assets,
    enemies_directory,
    tile_size,
    image_loader,
):
    enemy_directory = (
        enemies_directory / "priest_ghost"
    )

    for action in (
        "idle",
        "walk",
        "attack",
        "hurt",
        "death",
    ):
        _load_directional_animation(
            assets,
            enemy_directory,
            "priest_ghost",
            action,
            DIRECTIONAL_DIRECTIONS,
            DIRECTIONAL_FRAME_COUNT,
            tile_size,
            image_loader,
        )

    for frame_index in range(
        DIRECTIONAL_FRAME_COUNT
    ):
        source_index = frame_index + 1
        assets[
            (
                "enemy_priest_ghost_"
                f"transform_down_{frame_index}"
            )
        ] = image_loader(
            enemy_directory
            / "transform_down"
            / f"transform_down_{source_index:02d}.png",
            (tile_size, tile_size),
        )


def _load_sentinel_assets(
    assets,
    enemies_directory,
    tile_size,
    image_loader,
):
    enemy_directory = enemies_directory / "sentinel"

    for action in (
        "idle",
        "walk",
        "attack",
        "block",
        "hurt",
        "death",
    ):
        _load_directional_animation(
            assets,
            enemy_directory,
            "sentinel",
            action,
            DIRECTIONAL_DIRECTIONS,
            DIRECTIONAL_FRAME_COUNT,
            tile_size,
            image_loader,
        )


def _load_mimic_assets(assets, enemies_directory, tile_size, image_loader):
    directory = enemies_directory / MIMIC_TYPE
    for action in ("idle", "walk", "attack", "hurt", "death"):
        _load_directional_animation(
            assets, directory, MIMIC_TYPE, action, DIRECTIONAL_DIRECTIONS,
            DIRECTIONAL_FRAME_COUNT, tile_size, image_loader,
        )
    for index in range(DIRECTIONAL_FRAME_COUNT):
        assets[f"enemy_mimic_transform_down_{index}"] = image_loader(
            directory / "transform_down" / f"transform_down_{index + 1:02d}.png",
            (tile_size, tile_size),
        )


def load_enemy_animation_assets(
    assets,
    act_directory,
    tile_size,
    image_loader,
):
    enemies_directory = (
        act_directory / "enemies"
    )
    from acts.act_three.presentation.enemies.penitent_blade import load_assets

    load_assets(assets, act_directory, tile_size)

    from acts.act_three.presentation.bosses.confessor.assets import load_assets as load_confessor

    load_confessor(assets, act_directory, tile_size)

    _load_mimic_assets(assets, enemies_directory, tile_size, image_loader)

    _load_archer_assets(
        assets,
        enemies_directory,
        tile_size,
        image_loader,
    )

    _load_brute_assets(
        assets,
        enemies_directory,
        tile_size,
        image_loader,
    )

    _load_goblin_assets(
        assets,
        enemies_directory,
        tile_size,
        image_loader,
    )

    _load_priest_assets(
        assets,
        enemies_directory,
        tile_size,
        image_loader,
    )

    _load_priest_ghost_assets(
        assets,
        enemies_directory,
        tile_size,
        image_loader,
    )

    warden_directory = act_directory / "bosses" / "lantern_warden"
    assets["lantern_warden_soulfire"] = tuple(
        image_loader(
            warden_directory / "soulfire" / f"soulfire_{index:02d}.png",
            (tile_size, tile_size),
        )
        for index in range(1, SOULFIRE_VARIANT_COUNT + 1)
    )

    for frame_index in range(LANTERN_WARDEN_FRAME_COUNT):
        assets[f"enemy_lantern_warden_awaken_{frame_index}"] = image_loader(
            warden_directory / "awaken" / f"awaken_down_{frame_index + 1:02d}.png",
            (tile_size * 2, tile_size * 2),
        )

    for action in ("idle", "walk", "attack", "hurt", "death"):
        _load_directional_animation(
            assets,
            warden_directory,
            "lantern_warden",
            action,
            LANTERN_WARDEN_DIRECTIONS,
            LANTERN_WARDEN_FRAME_COUNT,
            tile_size * 2,
            image_loader,
        )

    _load_sentinel_assets(
        assets,
        enemies_directory,
        tile_size,
        image_loader,
    )
