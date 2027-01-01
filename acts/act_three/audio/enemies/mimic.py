import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.enemies.mimic.settings import ATTACK_IMPACT_MS, MIMIC_TYPE


class MimicSoundBank(EnemySoundBank):
    enemy_type = MIMIC_TYPE
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_2/mimic"
    attack_delay_ms = ATTACK_IMPACT_MS
    voice_groups = {"attack": "jaw", "hurt": "voice", "death": "voice"}
    profiles = {
        "attack": (0.25, 180, 1),
        "hurt": (0.18, 260, 2),
        "death": (0.25, 220, 3),
    }
    sound_patterns = {kind: f"mimic_{kind}_*.mp3" for kind in profiles}
