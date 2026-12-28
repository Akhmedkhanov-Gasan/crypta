import pygame

from acts.act_two.presentation.dialogue_panel import draw_act_two_dialogue
from acts.act_two.quests.seal_return import return_to_trader
from acts.act_two.quests.trader_seal import (
    FIRST_MEETING_LINES,
    advance_trader_dialogue,
)
from presentation.text import wrap_text


def _prompt_rectangles(surface_size):
    panel = pygame.Rect(0, 0, 440, 174)
    panel.center = (surface_size[0] // 2, surface_size[1] // 2)
    return panel, pygame.Rect(panel.x + 82, panel.y + 112, 132, 36), pygame.Rect(
        panel.x + 226, panel.y + 112, 132, 36,
    )


def draw_trader_seal_overlay(screen, game_state, fonts, sprites, mouse_position):
    quest = game_state.act_two_quests.trader_seal
    if quest.dialogue_page is not None:
        line = FIRST_MEETING_LINES[quest.dialogue_page]
        if not draw_act_two_dialogue(screen, "Trader", line, hint="Press Space to continue"):
            panel, _, _ = _prompt_rectangles(screen.get_size())
            panel.bottom = screen.get_height() - 36
            _draw_panel(screen, panel)
            _draw_centered(screen, fonts["heading"], "Trader", (219, 186, 131), (panel.centerx, panel.y + 23))
            for index, text in enumerate(wrap_text(fonts["text"], line, panel.width - 40)):
                _draw_centered(screen, fonts["text"], text, (211, 198, 181), (panel.centerx, panel.y + 51 + index * 19))
            _draw_centered(screen, fonts["text"], "Press Space to continue", (219, 186, 131), (panel.centerx, panel.bottom - 23))
        return
    if not quest.return_prompt_open:
        return

    panel, yes, no = _prompt_rectangles(screen.get_size())
    shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    shade.fill((8, 6, 7, 155))
    screen.blit(shade, (0, 0))
    _draw_panel(screen, panel)
    if seal := sprites.get("guild_seal"):
        screen.blit(seal, seal.get_rect(center=(panel.x + 41, panel.y + 38)))
    _draw_centered(screen, fonts["heading"], "Guild Seal", (219, 186, 131), (panel.centerx, panel.y + 34))
    pygame.draw.line(screen, (102, 76, 59), (panel.x + 28, panel.y + 58), (panel.right - 28, panel.y + 58))
    _draw_centered(screen, fonts["text"], "Return to the trader now?", (211, 198, 181), (panel.centerx, panel.y + 84))
    for label, rectangle in (("Yes [Y]", yes), ("No [N]", no)):
        hovered = mouse_position is not None and rectangle.collidepoint(mouse_position)
        pygame.draw.rect(screen, (76, 47, 40) if hovered else (41, 30, 30), rectangle, border_radius=3)
        pygame.draw.rect(screen, (209, 160, 89) if hovered else (125, 94, 66), rectangle, width=1, border_radius=3)
        _draw_centered(screen, fonts["controls"], label, (228, 205, 172), rectangle.center)


def _draw_panel(screen, panel):
    pygame.draw.rect(screen, (25, 20, 22), panel, border_radius=6)
    pygame.draw.rect(screen, (132, 96, 68), panel, width=2, border_radius=6)
    pygame.draw.rect(screen, (68, 49, 43), panel.inflate(-10, -10), width=1, border_radius=3)


def _draw_centered(screen, font, text, color, center):
    image = font.render(text, True, color)
    screen.blit(image, image.get_rect(center=center))


def handle_trader_seal_event(event, game_state, mouse_position, surface_size, current_time):
    quest = game_state.act_two_quests.trader_seal
    click = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
    key = event.key if event.type == pygame.KEYDOWN and not getattr(event, "repeat", False) else None
    if quest.dialogue_page is not None:
        if click or key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            advance_trader_dialogue(game_state)
        return

    _, yes, no = _prompt_rectangles(surface_size)
    if key == pygame.K_y or (click and mouse_position is not None and yes.collidepoint(mouse_position)):
        return_to_trader(game_state, current_time)
    elif key in (pygame.K_n, pygame.K_ESCAPE) or (
        click and mouse_position is not None and no.collidepoint(mouse_position)
    ):
        quest.return_prompt_open = False
