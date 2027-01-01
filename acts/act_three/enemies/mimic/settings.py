MIMIC_TYPE = "mimic"
BITE = "bite"
LUNGE = "lunging_bite"
SWEEP = "sweeping_bite"
ATTACK_ORDER = (BITE, LUNGE, SWEEP)
HEAVY_ATTACKS = (LUNGE, SWEEP)
ATTACK_DAMAGE = {
    BITE: ((4, 5), (3, 1)),
    LUNGE: ((6, 7), (3, 1)),
    SWEEP: ((5, 6), (3, 1)),
}
AWAKEN_DURATION_MS = 640
DEATH_DURATION_MS = 880
ATTACK_DURATION_MS = 480
ATTACK_IMPACT_MS = ATTACK_DURATION_MS // 2


def is_awakening(enemy, current_time):
    started_at = enemy.mimic_awaken_started_at
    return started_at >= 0 and 0 <= current_time - started_at < AWAKEN_DURATION_MS
