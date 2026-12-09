from math import ceil

from acts.act_three.enemies.balance import act_three_enemy_config


ARMORED_STATS = {
    "goblin": (24, 12, 5, {"iron_thrust": (7, 9), "iron_flank": (6, 8)}),
    "brute": (38, 18, 7, {"iron_cleave": (11, 13), "iron_slam": (14, 16)}),
    "archer": (22, 10, 5, {"iron_volley": (8, 10), "iron_pierce": (11, 13)}),
    "sentinel": (40, 20, 7, {"iron_lance": (10, 12), "iron_sweep": (12, 14)}),
    "priest": (28, 12, 6, {"iron_seal": (0, 0), "iron_hex": (8, 10)}),
}


def armored_config(enemy_type, depth):
    config = act_three_enemy_config(enemy_type, depth)
    health, armor, experience, attacks = ARMORED_STATS[enemy_type]
    steps = max(0, depth - 5)
    damage_bonus = (steps + 1) // 2
    config.update(
        max_health=ceil(health * (1 + steps * 0.10)),
        max_armor=ceil(armor * (1 + steps * 0.12)),
        experience_reward=experience + steps // 2,
        is_armored=True,
        dodge_chance=0.0,
        shield_durability=0,
        shield_cooldown=0,
        move_every=1,
        aggro_radius=max(8, config["aggro_radius"]),
        damage_by_mode={
            **config["damage_by_mode"],
            **{mode: (tuple(value + damage_bonus for value in values), (3, 1))
               for mode, values in attacks.items()},
        },
    )
    return config
