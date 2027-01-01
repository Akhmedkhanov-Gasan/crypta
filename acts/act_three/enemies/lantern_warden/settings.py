WARDEN_DEATH_FRAME_DURATIONS = (140, 160, 180, 140, 110, 220, 260, 350)
WARDEN_DEATH_DURATION_MS = sum(WARDEN_DEATH_FRAME_DURATIONS)
WARDEN_BLAST = "lantern_rupture"
WARDEN_BLAST_TURNS = 4
WARDEN_BLAST_COVER_DEPTH = 2
WARDEN_BLAST_CHANCE = 0.32
WARDEN_BLAST_COOLDOWN = 5
WARDEN_BLAST_LIMIT = 2


def warden_blast_turns_left(enemy):
    return max(1, enemy.attack_windup_turns_remaining + 1)


def warden_blast_charge_turns(enemy):
    return enemy.lantern_warden_blast_charge_turns or WARDEN_BLAST_TURNS


def warden_is_charging(enemy):
    return enemy.prepared_attack_mode == WARDEN_BLAST and bool(enemy.attack_targets)


def warden_is_enraged(enemy):
    return 0 < enemy.health <= enemy.max_health // 2
