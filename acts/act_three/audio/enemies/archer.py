import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.presentation.enemies.archer import ARCHER_ATTACK_DURATION_MS


class ArcherSoundBank(EnemySoundBank):
    enemy_type = "archer"
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/archer"
    attack_delay_ms = round(ARCHER_ATTACK_DURATION_MS * 0.45)
    voice_groups = {
        "aggro": "voice",
        "hurt": "voice",
        "prepare": "bow",
        "attack": "bow",
        "jump": "movement",
        "death": "death",
    }
    max_voices = 6
    per_enemy_cooldowns = True
    replace_equal_priority = True
    retry_pending = True
    profiles = {
        "aggro": (0.25, 1600, 0),
        "prepare": (0.30, 0, 4),
        "attack": (0.34, 0, 5),
        "jump": (0.30, 150, 3),
        "hurt": (0.32, 180, 2),
        "death": (0.36, 220, 6),
    }

    def movement_sound_kind(self, event):
        if (
            event.data.get("kind") == "retreat"
            and event.origin is not None
            and event.destination is not None
            and abs(event.destination[0] - event.origin[0])
            + abs(event.destination[1] - event.origin[1]) == 2
        ):
            return "jump"
        return None
