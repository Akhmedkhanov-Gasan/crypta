import pygame

from acts.act_three.presentation.tile_layers import _tile_for_gid
from acts.act_three.secrets.presentation import BREAK_FRAME_MS
from presentation.layout import ACT_THREE_TILE_SIZE


_DECOR_SPRITES = {}
_BREAK_DELAY_MS = BREAK_FRAME_MS * 2
_DEBRIS_DURATION_MS = BREAK_FRAME_MS * 5


def _decor_sprite(assets, decor):
    tiles = assets.get("tmx_tiles", {})
    gids = tuple(gid for _, gid in decor)
    key = id(tiles), gids
    if key not in _DECOR_SPRITES:
        sprite = pygame.Surface((ACT_THREE_TILE_SIZE, ACT_THREE_TILE_SIZE), pygame.SRCALPHA)
        for gid in gids:
            tile = _tile_for_gid(tiles, gid)
            if tile is not None:
                sprite.blit(tile, (0, 0))
        _DECOR_SPRITES[key] = sprite
    return _DECOR_SPRITES[key]


def draw_breaking_decor(context, current_time):
    size = ACT_THREE_TILE_SIZE
    for wall in context.floor.secret_walls:
        decor = wall.get("decor", [])
        if wall["started_at"] < 0 or not decor:
            continue
        elapsed = max(0, current_time - wall["started_at"])
        if elapsed >= _BREAK_DELAY_MS + _DEBRIS_DURATION_MS:
            continue
        column, row = wall["position"]
        x = column * size - context.camera_x
        y = row * size - context.camera_y
        sprite = _decor_sprite(context.tile_assets, decor)
        if elapsed < _BREAK_DELAY_MS:
            context.view_surface.blit(sprite, (x, y))
            continue
        progress = (elapsed - _BREAK_DELAY_MS) / _DEBRIS_DURATION_MS
        seconds = (elapsed - _BREAK_DELAY_MS) / 1000
        for piece_row in range(4):
            for piece_column in range(4):
                left = piece_column * size // 4
                top = piece_row * size // 4
                right = (piece_column + 1) * size // 4
                bottom = (piece_row + 1) * size // 4
                piece = sprite.subsurface((left, top, right - left, bottom - top)).copy()
                spin = ((piece_column * 17 + piece_row * 11) % 9 - 4) * 35
                piece = pygame.transform.rotate(piece, spin * progress)
                piece.set_alpha(round(255 * (1 - progress)))
                drift = (piece_column - 1.5) * size * 0.7 * seconds
                fall = size * (5 * seconds * seconds - (0.6 + piece_row * 0.12) * seconds)
                center = (
                    round(x + (left + right) / 2 + drift),
                    round(y + (top + bottom) / 2 + fall),
                )
                context.view_surface.blit(piece, piece.get_rect(center=center))
