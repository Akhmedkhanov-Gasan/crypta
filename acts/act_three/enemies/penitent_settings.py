LONG_THRUST = "penitent_long_thrust"
SIDESTEP_CUT = "penitent_sidestep_cut"
SCATTER_CUT = "penitent_scatter_cut"


CONFIG = {
    "display_name": "The Penitent Blade",
    "is_unique": True,
    "max_health": 520,
    "aggro_radius": 30,
    "wander_chance": 0.0,
    "move_every": 1,
    "attack_kind": "melee",
    "attack_range": 3,
    "retreat_jump_chance": 0.0,
    "dodge_chance": 0.0,
    "color": (161, 149, 124),
    "sleeping_color": (88, 81, 68),
    "damage_by_mode": {
        "melee": ((12, 15), (3, 1)),
        "penitent_cut": ((12, 15), (3, 1)),
        "penitent_lunge": ((15, 18), (3, 1)),
        LONG_THRUST: ((17, 21), (3, 1)),
        SIDESTEP_CUT: ((15, 19), (3, 1)),
        SCATTER_CUT: ((14, 18), (3, 1)),
        "penitent_combo": ((18, 22), (3, 1)),
        "penitent_verdict": ((22, 26), (3, 1)),
        "penitent_grab": ((20, 26), (3, 1)),
        "penitent_feint": ((37, 45), (4, 1)),
        "penitent_onslaught": ((28, 37), (3, 1)),
    },
}
