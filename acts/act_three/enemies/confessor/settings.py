CONFIG = {
    "display_name": "Confessor", "is_unique": True, "is_immobile": True, "max_health": 400,
    "aggro_radius": 30, "wander_chance": 0.0, "move_every": 1,
    "attack_kind": "melee", "attack_range": 2, "retreat_jump_chance": 0.0,
    "color": (135, 85, 116), "sleeping_color": (65, 43, 61),
    "damage_by_mode": {"melee": ((10, 13), (3, 1))},
}

THRESHOLDS = ((0.75, "chains"), (0.65, "obscure"), (0.50, "resist"), (0.20, "recapture"))
LINES = {
    "warning": "Don't come closer... Ahh! Please. It will see you!",
    "chains": "My hands... I can't stop them! Run. RUN NOW!",
    "obscure": "I can't... I can't bear to see it anymore...",
    "resist": "NO! These hands are mine! I will not obey you!",
    "recapture": "Not again... Help me hold it back!",
}
SCENE_DURATION = {"warning": 1000, "separate": 1100, "chains": 1400,
                  "chain_pull": 1250,
                  "obscure": 1400, "resist": 3100, "recapture": 2000,
                  "release": 1100, "death": 5600}

TORMENT_CYCLE_MS = 2200
DEATH_COLLAPSE_MS = 1900
PRISONER_RELEASE_START_MS = 2600
PRISONER_RELEASE_MS = 2200
