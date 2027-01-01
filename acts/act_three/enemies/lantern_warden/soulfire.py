from random import randint, sample

from acts.act_three.enemies.lantern_warden.settings import WARDEN_BLAST, warden_is_enraged
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from logic import can_move_between


SOULFIRE_DAMAGE = 5
SOULFIRE_MIN_TURNS = 1
SOULFIRE_MAX_TURNS = 3
RUPTURE_FIRE_MIN_PERCENT = 50
RUPTURE_FIRE_MAX_PERCENT = 65
RUPTURE_FIRE_MIN_TURNS = 3
RUPTURE_FIRE_MAX_TURNS = 5


def _rupture_fire_cells(floor, enemy, cells):
    cover = set(enemy.lantern_warden_blast_cover)
    protected = set(cover)
    exposed = set(cells) - cover
    for x, y in sorted(cover):
        exits = [
            (x + dx, y + dy)
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0))
            if (x + dx, y + dy) in exposed
            and (x + dx, y + dy) not in floor.lantern_warden_soulfire
            and can_move_between(floor.map, x, y, x + dx, y + dy, floor.barriers)
        ]
        if exits:
            protected.update(sample(exits, 1))

    return tuple(cell for cell in cells if cell not in protected)


def ignite_soulfire(floor, enemy, targets, mode):
    if not targets or not warden_is_enraged(enemy):
        return
    cells = tuple(dict.fromkeys(cell for cell in targets if cell not in floor.trial_safe_cells))
    if mode == WARDEN_BLAST:
        cells = _rupture_fire_cells(floor, enemy, cells)
        percent = randint(RUPTURE_FIRE_MIN_PERCENT, RUPTURE_FIRE_MAX_PERCENT)
        count = min(len(cells), (len(cells) * percent + 99) // 100)
        min_turns, max_turns = RUPTURE_FIRE_MIN_TURNS, RUPTURE_FIRE_MAX_TURNS
    else:
        count = min(len(cells), randint(2, 4))
        min_turns, max_turns = SOULFIRE_MIN_TURNS, SOULFIRE_MAX_TURNS

    for cell in sample(cells, count):
        turns = randint(min_turns, max_turns)
        floor.lantern_warden_soulfire[cell] = max(turns, floor.lantern_warden_soulfire.get(cell, 0))


def advance_soulfire(game_state):
    from systems.player_combat import damage_player

    floor = game_state.floor
    fires = floor.lantern_warden_soulfire
    if not fires:
        return
    position = (floor.player_column, floor.player_row)
    burning = position in fires
    for cell, turns in tuple(fires.items()):
        if turns <= 1:
            del fires[cell]
        else:
            fires[cell] = turns - 1
    if not burning or game_state.player.health <= 0:
        return
    damage = damage_player(game_state, SOULFIRE_DAMAGE, damage_kind="magic")
    game_state.emit(GameEvent(
        type=GameEventType.HIT, actor="soulfire", target="hero",
        destination=position, amount=damage, data={"kind": "soulfire"},
    ))
    add_log_message(game_state.combat_log, f"Soulfire scorches the hero for {damage}.", category="enemy_attack")
    if game_state.player.health <= 0:
        game_state.emit(GameEvent(
            type=GameEventType.DEATH, actor="hero", destination=position,
            data={"cause": "soulfire"},
        ))
        add_log_message(game_state.combat_log, "The hero has fallen.", category="death")
