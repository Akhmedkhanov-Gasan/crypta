import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.presentation.enemies.brute import BRUTE_ATTACK_DURATION_MS


class BruteSoundBank(EnemySoundBank):
    enemy_type = "brute"
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/brute"
    attack_delay_ms = round(BRUTE_ATTACK_DURATION_MS * 0.5)
    distance_rolloff = 0.07
    voice_groups = {
        "aggro": "voice",
        "hurt": "voice",
        "prepare": "ability",
        "attack": "ability",
        "death": "death",
    }
    max_voices = 8
    per_enemy_cooldowns = True
    replace_equal_priority = True
    retry_pending = True
    profiles = {
        "aggro": (0.35, 1800, 0),
        "prepare": (0.30, 0, 4),
        "hurt": (0.50, 180, 2),
        "attack": (0.40, 0, 5),
        "death": (0.52, 220, 6),
    }
