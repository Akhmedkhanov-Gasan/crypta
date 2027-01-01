import pygame

import resource_store as resources
from acts.act_three.presentation.hud.layout import (
    get_act_three_hud_layout,
    get_layout_rect,
)
from presentation.layout import ASSET_ROOT
from acts.act_three.presentation.hud.status_effects import load_status_assets
from acts.act_three.cartography.assets import load_map_assets


_UI_DIRECTORY = ASSET_ROOT / "ui" / "act_3"

_ART_PATHS = {
    "hud_top_bar_frame": _UI_DIRECTORY / "top_bar_frame.png",
    "hud_hp_fill": _UI_DIRECTORY / "hp_fill.png",
    "hud_xp_fill": _UI_DIRECTORY / "xp_fill.png",
    "hud_journal_panel_frame": (
        _UI_DIRECTORY / "journal_panel_frame.png"
    ),
    "hud_journal_scrollbar_thumb": (
        _UI_DIRECTORY / "journal_scrollbar_thumb.png"
    ),
    "hud_combat_log_frame": (
        _UI_DIRECTORY / "combat_log_frame.png"
    ),
    "hud_gold_icon": _UI_DIRECTORY / "gold_icon.png",
    "hud_tabs_frame": _UI_DIRECTORY / "tabs_frame.png",
    "hud_level_up_indicator": _UI_DIRECTORY / "level_up_indicator.png",
    "hud_character_panel_frame": (
        _UI_DIRECTORY / "character_panel_frame.png"
    ),
    "hud_character_panel_button_active": _UI_DIRECTORY / "button_active.png",
    "hud_character_panel_button_deactive": _UI_DIRECTORY / "button_deactive.png",
}

_ART_RECTS = {
    "hud_boss_hp_fill": ("boss_hp", "fill"),
    "hud_boss_hp_frame": ("boss_hp", "frame"),
    "hud_top_bar_frame": ("top_bar", "frame"),
    "hud_hp_fill": ("top_bar", "hp_fill"),
    "hud_xp_fill": ("top_bar", "xp_fill"),
    "hud_journal_panel_frame": ("journal_panel", "frame"),
    "hud_journal_scrollbar_thumb": (
        "journal_panel",
        "scrollbar",
        "thumb",
    ),
    "hud_combat_log_frame": (
        "down_bar",
        "combat_log",
        "frame",
    ),
    "hud_gold_icon": ("down_bar", "gold", "icon"),
    "hud_tabs_frame": ("right_bar", "tabs", "frame"),
    "hud_level_up_indicator": ("right_bar", "tabs", "level_up_indicator"),
    "hud_character_panel_frame": (
        "right_bar",
        "character_panel",
        "frame",
    ),
    "hud_character_panel_button_active": (
        "right_bar",
        "character_panel",
        "confirm",
        "button_active",
    ),
    "hud_character_panel_button_deactive": (
        "right_bar",
        "character_panel",
        "confirm",
        "button_deactive",
    ),
}

_PLAYER_DIRECTORY = ASSET_ROOT / "act_3" / "player"

_PORTRAIT_PATHS = {
    subclass: _PLAYER_DIRECTORY / subclass / filename
    for subclass, filename in (
        ("assassin", "portrait.png"),
        ("berserker", "portrait.png"),
        ("paladin", "portrait.png"),
        ("archer", "portrait.png",),
        ("warlock", "portrait.png"),
        ("summoner", "portrait.png"),
    )
}


def _load_scaled_image(path, rectangle):
    image = resources.load_image(str(path)).convert_alpha()
    return pygame.transform.smoothscale(
        image,
        rectangle.size,
    )


def _load_belt_images(layout):
    down_bar = layout["down_bar"]
    art = down_bar["belt_art"]
    nodes = [art["background"]]
    for slot in down_bar["consumable_belt"]["slots"].values():
        nodes.extend(slot[name] for name in ("background", "number") if slot.get(name) is not None)
    nodes.extend(down_bar["abilities"].get("ornaments", {}).values())
    for slot in down_bar["abilities"]["slots"].values():
        if slot.get("frame") is not None:
            nodes.append(slot["frame"])
        if slot.get("letter") is not None:
            nodes.append(slot["letter"])
        if slot["plug"] is not None:
            nodes.append(slot["plug"])
    return {
        name: resources.load_image(
            str(_UI_DIRECTORY / "consumable_belt_frames" / name)
        ).convert_alpha()
        for name in dict.fromkeys(node["asset"] for node in nodes)
    }


def load_act_three_hud_assets():
    layout = get_act_three_hud_layout()

    assets = {
        "act_three_map_images": load_map_assets(layout),
        "hud_belt_feedback": {},
        "act_three_hud_layout": layout,
        "hud_status_images": load_status_assets(_UI_DIRECTORY),
        "hud_source_images": {},
    }

    assets["hud_belt_images"] = _load_belt_images(layout)
    assets["hud_belt_image_cache"] = {}

    boss_hp = layout["boss_hp"]
    art_paths = {
        **_ART_PATHS,
        "hud_boss_hp_fill": boss_hp["fill"]["asset"],
        "hud_boss_hp_frame": boss_hp["frame"]["asset"],
    }
    for asset_name, path in art_paths.items():
        assets["hud_source_images"][asset_name] = resources.load_image(
            str(path)
        ).convert_alpha()
        rectangle = get_layout_rect(
            layout,
            *_ART_RECTS[asset_name],
        )
        assets[asset_name] = _load_scaled_image(
            path,
            rectangle,
        )

    for name in (
        "frame_equipment",
        "level_equipment",
        "icon",
        "sword",
        "armor",
        "minus_icon",
        "plus_icon",
        "inventory_baclground",
        "slot_baclground",
        "inventory_decoration",
        "equipment_decoration",
        "inventory_seal",
        "equipment_seal",
    ):
        assets[f"hud_panel_{name}"] = resources.load_image(
            str(_UI_DIRECTORY / f"{name}.png")
        ).convert_alpha()

    portrait_rectangle = get_layout_rect(
        layout,
        "top_bar",
        "portrait",
    )

    assets["hud_portraits"] = {
        subclass: _load_scaled_image(
            path,
            portrait_rectangle,
        )
        for subclass, path in _PORTRAIT_PATHS.items()
    }

    assets["hud_portrait_sources"] = {
        subclass: resources.load_image(str(path)).convert_alpha()
        for subclass, path in _PORTRAIT_PATHS.items()
    }

    candles_directory = (
        _UI_DIRECTORY / "candles"
    )

    assets["hud_candle_flames"] = {}
    assets["hud_candle_sources"] = {}

    for candle_name in ("small", "large"):
        candle_layout = layout["top_bar"]["candles"][
            candle_name
        ]
        candle_rectangle = get_layout_rect(
            layout,
            "top_bar",
            "candles",
            candle_name,
        )

        assets["hud_candle_sources"][candle_name] = tuple(
            resources.load_image(
                str(candles_directory / candle_name / frame_name)
            ).convert_alpha()
            for frame_name in candle_layout["frames"]
        )

        assets["hud_candle_flames"][candle_name] = tuple(
            _load_scaled_image(
                candles_directory
                / candle_name
                / frame_name,
                candle_rectangle,
            )
            for frame_name in candle_layout["frames"]
        )

    return assets
