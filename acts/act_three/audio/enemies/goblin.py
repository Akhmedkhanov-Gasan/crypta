import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank


class GoblinSoundBank(EnemySoundBank):
    enemy_type = "goblin"
    directory = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/goblin"
    profiles = {
        "aggro": (0.20, 1400, 0),
        "hurt": (0.18, 260, 2),
        "attack": (0.25, 180, 1),
        "death": (0.24, 220, 3),
        "summon": (0.28, 700, 4),
    }
