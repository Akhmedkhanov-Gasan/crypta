import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.presentation.enemies.sentinel import SENTINEL_ATTACK_DURATION_MS
from game.events import GameEventType


class SentinelSoundBank(EnemySoundBank):
    enemy_type = "sentinel"
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/sentinel"
    attack_delay_ms = round(SENTINEL_ATTACK_DURATION_MS * 0.45)
    attack_kinds = ("attack", "shield_counter")
    voice_groups = {
        "aggro": "voice",
        "hurt": "voice",
        "prepare": "weapon",
        "attack": "weapon",
        "shield_counter": "weapon",
        "block": "shield",
        "death": "death",
    }
    max_voices = 6
    per_enemy_cooldowns = True
    replace_equal_priority = True
    retry_pending = True
    profiles = {
        "aggro": (0.28, 1600, 0),
        "prepare": (0.30, 0, 4),
        "attack": (0.35, 0, 5),
        "shield_counter": (0.38, 0, 5),
        "block": (0.32, 120, 3),
        "hurt": (0.34, 180, 2),
        "death": (0.38, 220, 6),
    }

    def extra_sound_kind(self, event):
        if event.type is GameEventType.HIT and event.data.get("blocked", False):
            return "block"
        if event.type is GameEventType.ATTACK and event.data.get("mode") == "shield_counter":
            return "shield_counter"
        return None
