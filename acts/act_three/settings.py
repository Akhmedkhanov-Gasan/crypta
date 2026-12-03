from game.attributes import PlayerBaseStats
ACT_THREE_VISION_RADIUS_TILES = 6
ACT_THREE_EXPLORED_FOG_ALPHA = 250
ACT_THREE_FOG_INNER_RADIUS_TILES = 1.50
ACT_THREE_FOG_OUTER_RADIUS_TILES = 5.0
ACT_THREE_CURRENT_REVEAL_ALPHA = 200

ASSASSIN_SHADOW_STEP_DURATION_MS = 800
ASSASSIN_TELEPORT_CHARGES = 3
ASSASSIN_ULTIMATE_CHARGES = 8
ASSASSIN_ULTIMATE_RANGE = 4
ASSASSIN_ULTIMATE_MAX_MARKS = 5
ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER = 1.5
ASSASSIN_ULTIMATE_PRELUDE_MS = 320
ASSASSIN_ULTIMATE_STEP_MS = 800
ASSASSIN_ULTIMATE_OUTRO_MS = 320
ASSASSIN_ULTIMATE_FINAL_IMPACT_MS = 760
ASSASSIN_ULTIMATE_CAMERA_TRAVEL_RATIO = 0.40
ASSASSIN_SHADOW_REFLEX_DAGGER_RELEASE_MS = 55
ASSASSIN_SHADOW_REFLEX_DAGGER_TRAVEL_MS = 320
ASSASSIN_SHADOW_REFLEX_DAGGER_IMPACT_MS = 130
ASSASSIN_SHADOW_REFLEX_LABEL_MS = 950
ASSASSIN_SHADOW_REFLEX_LABEL_RISE = 18

ARCHER_BASIC_ATTACK_RANGE = 3
ARCHER_EMPOWERED_SHOT_CHARGES = 3
ARCHER_EMPOWERED_SHOT_PROJECTILE_MS = 260
ARCHER_LEAP_CHARGES = 3
ARCHER_LEAP_RANGE = 3
ARCHER_LEAP_DURATION_MS = 320
ARCHER_BARRAGE_ZONE_CHARGES = 8
ARCHER_BARRAGE_ZONE_SIZE = 5

BERSERKER_RAGE_INJURED_HEALTH_RATIO = 0.50
BERSERKER_RAGE_CRITICAL_HEALTH_RATIO = 0.25
BERSERKER_RAGE_INJURED_DAMAGE_MULTIPLIER = 1.25
BERSERKER_RAGE_CRITICAL_DAMAGE_MULTIPLIER = 1.50
BERSERKER_CRUSHING_LEAP_CHARGES = 3
BERSERKER_CRUSHING_LEAP_RANGE = 3
BERSERKER_RENDING_SPIN_ANIMATION_MS = 640
BERSERKER_LAST_RAGE_CHARGES = 8
BERSERKER_LAST_RAGE_HITS = 8
BERSERKER_LAST_RAGE_ANIMATION_MS = 1040

PALADIN_HOLY_HAND_CHARGES = 3
PALADIN_HOLY_HAND_HEALING = 4
PALADIN_HOLY_HAND_EFFECT_MS = 650
PALADIN_SHIELD_CHARGE_CHARGES = 4
PALADIN_SHIELD_CHARGE_RANGE = 4
PALADIN_SHIELD_CHARGE_WINDUP_MS = 260
PALADIN_SHIELD_CHARGE_TRAVEL_MS = 520
PALADIN_SHIELD_CHARGE_IMPACT_MS = 280
PALADIN_SHIELD_CHARGE_TOTAL_MS = (
    PALADIN_SHIELD_CHARGE_WINDUP_MS
    + PALADIN_SHIELD_CHARGE_TRAVEL_MS
    + PALADIN_SHIELD_CHARGE_IMPACT_MS
)
PALADIN_SHIELD_CHARGE_STUN_TURNS = 1
PALADIN_SHIELD_BASH_CONTACT_MS = 320
PALADIN_SHIELD_BASH_DURATION_MS = (
    PALADIN_SHIELD_BASH_CONTACT_MS + PALADIN_SHIELD_CHARGE_IMPACT_MS
)

PALADIN_SACRED_GROUND_CHARGES = 8
PALADIN_SACRED_GROUND_RADIUS = 1
PALADIN_SACRED_GROUND_HITS = 6
PALADIN_SACRED_GROUND_DAMAGE_MIN = 2
PALADIN_SACRED_GROUND_DAMAGE_MAX = 4
PALADIN_SACRED_GROUND_CAST_MS = 1600
PALADIN_SACRED_GROUND_IMPACT_MS = round(
    PALADIN_SACRED_GROUND_CAST_MS * 0.60
)
PALADIN_SACRED_GROUND_LIGHTNING_MS = 520


MAGE_ARCANE_BURST_RANGE = 4
MAGE_ARCANE_BURST_EFFECT_MS = 1000

WARLOCK_BASIC_ATTACK_RANGE = ARCHER_BASIC_ATTACK_RANGE
WARLOCK_DEMON_FORM_HEALTH_DRAIN = 1
WARLOCK_DEMON_FORM_DAMAGE_MULTIPLIER = 1.75
WARLOCK_DEMON_FORM_TRANSFORM_MS = 640
WARLOCK_CURSE_TURNS = 6
WARLOCK_CURSE_RANGE = 5
WARLOCK_CURSE_DAMAGE_MULTIPLIER = 1.50

SUMMONER_FAMILIAR_CHARGES = 3
SUMMONER_FAMILIAR_AGGRO_RANGE = 3
SUMMONER_FAMILIAR_LEASH_RANGE = 3
SUMMONER_ATTACK_RANGE = 3
SUMMONER_ATTACK_RANGE_WITHOUT_FAMILIAR = 2
SUMMONER_TRUE_FORM_CHARGES = 8
SUMMONER_TRUE_FORM_HEALTH_BONUS = 8
SUMMONER_TRUE_FORM_DAMAGE_BONUS = 3
SUMMONER_TRUE_FORM_HEALTH_DRAIN = 1

# Base stats for every Act Three subclass, excluding run upgrades.
# They currently match their parent classes and can be balanced independently.
SUBCLASS_BASE_STATS = {
    "berserker": PlayerBaseStats(
        max_health=16,
        damage_min=2,
        damage_max=3,
    ),
    "paladin": PlayerBaseStats(
        max_health=16,
        damage_min=2,
        damage_max=3,
    ),
    "assassin": PlayerBaseStats(
        max_health=10,
        damage_min=2,
        damage_max=3,
        crit_chance=0.10,
        dodge_chance=0.10,
    ),
    "archer": PlayerBaseStats(
        max_health=10,
        damage_min=2,
        damage_max=3,
        crit_chance=0.10,
        dodge_chance=0.10,
    ),
    "warlock": PlayerBaseStats(
        max_health=12,
        damage_min=2,
        damage_max=3,
    ),
    "summoner": PlayerBaseStats(
        max_health=12,
        damage_min=2,
        damage_max=3,
    ),
}

ACT_THREE_CELLS_PER_CRATE = 38
ACT_THREE_MAX_CRATES_PER_ROOM = 3


ACT_THREE_ENCOUNTER_SETTINGS = {
    1: {
        "enabled": False,
        "enemy_weights": {
            "archer": 4,
            "brute": 3,
            "sentinel": 2,
            "priest": 1,
        },
        "min_enemies": 0,
        "max_enemies": 0,
        "minimum_spacing": 2,
        "minimum_player_distance": 4,
        "maximum_per_room": 0,
        "cells_per_enemy": 28,
    },
    2: {
        "enabled": True,
        "enemy_weights": {
            "goblin": 5,
            "archer": 3,
            "brute": 3,
            "sentinel": 2,
            "priest": 3,
        },
        "minimum_enemy_counts": {"goblin": 6, "priest": 3},
        "min_enemies": 24,
        "max_enemies": 30,
        "minimum_spacing": 2,
        "minimum_player_distance": 7,
        "maximum_per_room": 5,
        "cells_per_enemy": 16,
        "min_group_size": 2,
        "max_group_size": 3,
    },
    3: {
        "enabled": True,
        "enemy_weights": {"goblin": 5, "archer": 3, "brute": 3, "sentinel": 3, "priest": 4},
        "minimum_enemy_counts": {"goblin": 8, "priest": 4},
        "min_enemies": 32,
        "max_enemies": 38,
        "minimum_spacing": 2,
        "minimum_player_distance": 7,
        "maximum_per_room": 6,
        "cells_per_enemy": 14,
        "min_group_size": 3,
        "max_group_size": 4,
    },

}
