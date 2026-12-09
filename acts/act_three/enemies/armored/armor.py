import pygame

from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType


def absorb_armor_damage(game_state, enemy, damage):
    if damage <= 0 or enemy.armor <= 0:
        return damage
    absorbed = min(enemy.armor, damage)
    enemy.armor -= absorbed
    enemy.armor_hit_started_at = pygame.time.get_ticks()
    game_state.emit(GameEvent(
        type=GameEventType.HIT, actor="armor", target=enemy.name,
        destination=(enemy.column, enemy.row), amount=absorbed,
        data={"kind": "armor_hit", "blocked": True, "enemy_type": enemy.type},
    ))
    if enemy.armor == 0:
        enemy.armor_broken_started_at = enemy.armor_hit_started_at
        add_log_message(game_state.combat_log, f"{enemy.name}'s armor shatters.", category="defense")
    return damage - absorbed
