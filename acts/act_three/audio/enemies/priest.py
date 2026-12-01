import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.presentation.enemies.priest import PRIEST_CAST_DURATION_MS
from game.events import GameEventType
from game.state import EnemyBehaviorState


class PriestSoundBank(EnemySoundBank):
    enemy_type = "priest"
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/priest"
    prepare_states = (
        EnemyBehaviorState.PREPARING_ATTACK,
        EnemyBehaviorState.PREPARING_HEAL,
    )
    attack_delay_ms = round(PRIEST_CAST_DURATION_MS * 0.45)
    voice_groups = {
        "aggro": "voice",
        "hurt": "voice",
        "prepare": "magic",
        "attack": "magic",
        "heal": "magic",
        "death": "death",
    }
    max_voices = 6
    per_enemy_cooldowns = True
    replace_equal_priority = True
    retry_pending = True
    profiles = {
        "aggro": (0.26, 1600, 0),
        "prepare": (0.30, 0, 4),
        "attack": (0.35, 0, 5),
        "heal": (0.34, 180, 5),
        "hurt": (0.33, 180, 2),
        "death": (0.36, 220, 7),
    }

    def extra_sound_kind(self, event):
        if event.type is GameEventType.PREPARE_HEAL:
            return "prepare"
        if event.type is GameEventType.HEAL and (event.amount or 0) > 0:
            return "heal"
        return None
