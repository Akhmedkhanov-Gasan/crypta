
import pygame

from acts.act_three.presentation.npcs import draw_npc_dialog
from acts.act_three.presentation.trader import draw_trader
from acts.act_three.presentation.blacksmith import draw_blacksmith
from acts.act_three.rune_master.presentation import draw_rune_menu
from acts.act_three.presentation.dialogue_panel import draw_dialogue_panel
from acts.act_three.presentation.sidebar import (
    _draw_act_three_sidebar,
)

from acts.act_three.presentation.world import _draw_act_three_world
from presentation.floor_progress import (
    draw_floor_indicator,
)
from presentation.layout import (
    ACT_THREE_VIEW_HEIGHT,
    ACT_THREE_VIEW_WIDTH,
    ACT_THREE_VIEW_X,
    ACT_THREE_VIEW_Y,
)
from settings import TEXT_COLOR


def draw_act_three_gameplay(
    screen,
    game_state,
    fonts,
    assets,
    current_time,
    mouse_position=None,
    *,
    defer_interface=False,
):
    if game_state.player.health <= 0:
        from acts.act_three.death import advance_death_scene
        from acts.act_three.presentation.death_scene import draw_death_scene

        advance_death_scene(game_state, current_time)
        scene = game_state.act_three.death_scene
        if scene["background"] is None:
            screen.fill((0, 0, 0))
            scene["camera"], scene["player_position"] = _draw_act_three_world(
                screen, game_state, fonts, assets, scene["frozen_at"], hide_player=True,
            )
            scene["background"] = screen.copy()
            scene["grayscale"] = pygame.transform.grayscale(scene["background"])
        screen.blit(scene["background"], (0, 0))
        if not defer_interface:
            draw_death_scene(screen, game_state, fonts, assets, current_time)
        return
    screen.fill((0, 0, 0))
    _draw_act_three_world(
        screen,
        game_state,
        fonts,
        assets,
        current_time,
    )
    if game_state.act_three_transition_open:
        return
    from acts.act_three.presentation.trials.warlock import draw_spirit_view

    draw_spirit_view(screen, game_state, assets, current_time)
    passage = game_state.floor.act_three_hidden_passage
    if passage is not None and passage["location"] == "pre_oracle":
        label = fonts["text"].render("ORACLE'S APPROACH", True, TEXT_COLOR)
        screen.blit(label, label.get_rect(midtop=(ACT_THREE_VIEW_X + ACT_THREE_VIEW_WIDTH // 2, 2)))
    else:
        draw_floor_indicator(
            screen,
            fonts["text"],
            game_state.floor_index,
            ACT_THREE_VIEW_X
            + ACT_THREE_VIEW_WIDTH // 2,
            top=2,
        )
    from acts.act_three.presentation.trials.berserker import draw_reset_hint

    draw_reset_hint(
        screen, game_state.floor.crushing_trial, fonts["text"],
        ACT_THREE_VIEW_X + ACT_THREE_VIEW_WIDTH // 2,
        2 + fonts["text"].get_linesize() + 8, current_time,
    )
    from acts.act_three.presentation.trials.paladin import draw_hint as draw_shield_hint

    draw_shield_hint(screen, game_state.floor.shield_trial, fonts["text"], 2 + fonts["text"].get_linesize() + 8)
    if defer_interface:
        return
    _draw_act_three_sidebar(
        screen,
        game_state,
        fonts,
        assets,
        current_time,
        mouse_position,
    )
    draw_act_three_foreground(
        screen, game_state, fonts, assets, current_time, mouse_position=mouse_position,
    )


def draw_act_three_foreground(
    screen, game_state, fonts, assets, current_time, background=None, *, mouse_position=None, defer_rune_menu=False,
):
    if game_state.player.health <= 0:
        from acts.act_three.presentation.death_scene import draw_death_scene

        draw_death_scene(screen, game_state, fonts, assets, current_time)
        return
    if game_state.act_three_transition_open:
        return
    if game_state.act_three.altar_menu_open:
        from acts.act_three.bloody_altar.presentation import draw_altar_menu

        if not defer_rune_menu:
            draw_altar_menu(screen, game_state, current_time, mouse_position)
        return
    from acts.act_three.presentation.enemies.lantern_warden.encounter import draw_encounter_dialogue

    draw_encounter_dialogue(screen, game_state, fonts)
    from acts.act_three.presentation.bosses.confessor.renderer import draw_interface

    draw_interface(screen, game_state, fonts, current_time)
    from acts.act_three.hidden_passages.presentation import draw_travel_fade

    draw_travel_fade(screen, game_state)
    if not (
        (defer_rune_menu and game_state.act_three.rune_menu is not None)
        or draw_rune_menu(screen, game_state, assets, current_time, mouse_position)
        or draw_trader(screen, game_state, assets, current_time, mouse_position)
        or draw_blacksmith(screen, game_state, fonts, assets, current_time)
    ):
        draw_npc_dialog(screen, game_state, fonts)

    queue = game_state.act_three.dialogue_queue
    if queue and queue[0]["started_at"] >= 0 and game_state.player.health > 0:
        line = queue[0]
        draw_dialogue_panel(screen, fonts, line["speaker"], text=line["message"], close_label="SPACE / CLICK - CONTINUE")

    if game_state.game_won:
        overlay = pygame.Surface(
            (ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_HEIGHT),
            pygame.SRCALPHA,
        )
        overlay.fill((0, 0, 0, 170))
        screen.blit(
            overlay,
            (ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y),
        )
        message = "VICTORY - PRESS R TO RESTART"
        message_surface = fonts["heading"].render(
            message,
            True,
            TEXT_COLOR,
        )
        screen.blit(
            message_surface,
            message_surface.get_rect(
                center=(
                    ACT_THREE_VIEW_X
                    + ACT_THREE_VIEW_WIDTH // 2,
                    ACT_THREE_VIEW_Y
                    + ACT_THREE_VIEW_HEIGHT // 2,
                )
            ),
        )
