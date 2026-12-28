import pygame

from acts.ground_items import (
    ground_items,
    ground_items_at_player,
)


def ground_item_window_layout(size, count, selected, *, act_three=False, scale=1.0):
    def px(value):
        return max(1, round(value * scale))

    width = min(px(520 if act_three else 480), size[0] - px(32))
    row_spacing = px(66 if act_three else 42)
    available_rows = max(1, (size[1] - px(160)) // row_spacing)
    row_count = min(6 if act_three else 8, available_rows, max(1, count))
    height = px(116) + row_count * row_spacing

    panel = pygame.Rect(0, 0, width, height)
    panel.center = (size[0] // 2, size[1] // 2)

    close_button = pygame.Rect(
        panel.right - px(42),
        panel.top + px(12),
        px(28),
        px(28),
    )

    selected = max(0, min(selected, max(0, count - 1)))
    first = selected // row_count * row_count

    rows = tuple(
        (
            index,
            pygame.Rect(
                panel.left + px(16),
                panel.top + px(54) + row * row_spacing,
                panel.width - px(32),
                row_spacing - px(4),
            ),
        )
        for row, index in enumerate(
            range(first, min(first + row_count, count))
        )
    )

    return panel, close_button, rows


def draw_ground_items(
    screen,
    game_state,
    sprites,
    current_time,
    tile_size,
    offset,
    separate_sources=(),
    *,
    pile_sprites=(),
    highlight=False,
):
    floor = game_state.floor
    grouped = {}

    for item in ground_items(game_state, current_time):
        if item.position not in floor.visible_cells:
            continue
        grouped.setdefault(item.position, []).append(item)

    for position, items in grouped.items():
        rare = None
        if floor.presentation_act == 3:
            from acts.act_three.presentation.items.ground_highlight import RARE_DROPS

            rare = next((item for item in items if item.kind in RARE_DROPS), None)
        if (
            len(items) == 1
            and items[0].source in separate_sources
        ):
            continue

        if rare is not None:
            sprite = sprites[rare.sprite_name]
        elif floor.presentation_act == 3 and all(item.kind == "gold" for item in items):
            amount = sum(item.amount for item in items)
            sprite = sprites["coin_pile" if amount > 1 else "coin"]
        elif len(items) > 1 and pile_sprites:
            pile_index = hash((floor.visual_seed, position)) % len(pile_sprites)
            sprite = pile_sprites[pile_index]
        else:
            sprite_name = "item_pile" if len(items) > 1 else items[0].sprite_name
            sprite = sprites[sprite_name]
        if sprite.get_size() != (tile_size, tile_size):
            sprite = pygame.transform.scale(
                sprite,
                (tile_size, tile_size),
            )

        draw_sprite = screen.blit
        if highlight:
            from acts.act_three.presentation.items.ground_highlight import draw_ground_sprite

            draw_sprite = lambda image, position: draw_ground_sprite(screen, image, position, current_time, rare.kind if rare else None)
        draw_sprite(
            sprite,
            (
                offset[0] + position[0] * tile_size,
                offset[1] + position[1] * tile_size,
            ),
        )


def draw_ground_item_window(
    screen,
    game_state,
    window,
    sprites,
    fonts,
    current_time,
    *,
    scale=1.0,
    transitions=None,
):
    if transitions is not None:
        transitions.draw(
            "loot", screen, window.is_open, current_time,
            lambda layer: draw_ground_item_window(
                layer, game_state, window, sprites, fonts, current_time, scale=scale,
            ),
            offset=(0, 0),
        )
        return
    if not window.is_open:
        return

    items = ground_items_at_player(game_state, current_time)
    if not items:
        return

    selected = min(window.selected, len(items) - 1)
    act_three = game_state.floor.presentation_act == 3
    panel, close_button, rows = ground_item_window_layout(
        screen.get_size(),
        len(items),
        selected,
        act_three=act_three,
        scale=scale,
    )

    if game_state.floor.presentation_act == 2:
        from acts.act_two.presentation.items.loot_window import draw_loot_window

        draw_loot_window(screen, items, selected, panel, close_button, rows, sprites, fonts)
        return

    if act_three:
        from acts.act_three.presentation.items.loot_window import draw_loot_window

        draw_loot_window(screen, items, selected, panel, close_button, rows, sprites, scale=scale)
        return

    shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 130))
    screen.blit(shade, (0, 0))

    pygame.draw.rect(
        screen,
        (24, 21, 27),
        panel,
        border_radius=8,
    )
    pygame.draw.rect(
        screen,
        (153, 126, 83),
        panel,
        width=2,
        border_radius=8,
    )

    title = fonts["heading"].render(
        f"Items on the ground ({len(items)})",
        True,
        (239, 222, 183),
    )
    screen.blit(title, (panel.left + 16, panel.top + 18))

    pygame.draw.rect(
        screen,
        (63, 43, 45),
        close_button,
        border_radius=4,
    )
    close_text = fonts["text"].render(
        "X",
        True,
        (239, 222, 183),
    )
    screen.blit(
        close_text,
        close_text.get_rect(center=close_button.center),
    )

    for index, rect in rows:
        item = items[index]
        pygame.draw.rect(
            screen,
            (83, 65, 43) if index == selected else (39, 34, 41),
            rect,
            border_radius=4,
        )

        sprite = sprites[item.sprite_name]
        icon = pygame.transform.scale(sprite, (28, 28))
        screen.blit(icon, (rect.left + 6, rect.top + 5))

        name = fonts["text"].render(
            item.name,
            True,
            (243, 230, 203),
        )
        screen.blit(
            name,
            (
                rect.left + 44,
                rect.centery - name.get_height() // 2,
            ),
        )

    controls_font = fonts["log"]
    take_keys = "G / Enter / click: take"
    controls = controls_font.render(
        f"WASD / arrows: select   {take_keys}",
        True,
        (198, 187, 168),
    )
    screen.blit(
        controls,
        (panel.left + 16, panel.bottom - 48),
    )

    footer = controls_font.render(
        f"{selected + 1}/{len(items)}   Wheel: select   Esc: close",
        True,
        (198, 187, 168),
    )
    screen.blit(
        footer,
        (panel.left + 16, panel.bottom - 27),
    )
    
