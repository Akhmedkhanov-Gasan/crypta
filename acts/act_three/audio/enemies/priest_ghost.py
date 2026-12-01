import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.presentation.enemies.priest_ghost import PRIEST_GHOST_ATTACK_EFFECT_DELAY_MS
from game.events import GameEventType


class PriestGhostSoundBank(EnemySoundBank):
    enemy_type = "priest_ghost"
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/priest_ghost"
    sound_directories = {
        "rebirth": resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/priest/rebirth",
    }
    attack_delay_ms = PRIEST_GHOST_ATTACK_EFFECT_DELAY_MS
    voice_groups = {
        "hurt": "voice",
        "prepare": "magic",
        "attack": "magic",
        "rebirth": "transform",
        "death": "death",
    }
    max_voices = 6
    per_enemy_cooldowns = True
    replace_equal_priority = True
    retry_pending = True
    profiles = {
        "prepare": (0.30, 0, 4),
        "attack": (0.35, 0, 5),
        "hurt": (0.33, 180, 2),
        "death": (0.36, 220, 7),
        "rebirth": (0.40, 500, 6),
    }

    def extra_sound_kind(self, event):
        if (
            event.type is GameEventType.ENVIRONMENT
            and event.data.get("kind") == "enemy_death_spawn"
            and event.data.get("source_enemy_type") == "priest"
            and event.data.get("enemy_type") == "priest_ghost"
        ):
            return "rebirth"
        return None
