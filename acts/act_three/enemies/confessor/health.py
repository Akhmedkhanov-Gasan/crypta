from acts.act_three.enemies.confessor.settings import THRESHOLDS


def limit_damage(enemy, damage):
    encounter = enemy.confessor
    if encounter is None:
        return damage
    if encounter["scene"] or encounter["pending"] or encounter["phase"] not in ("combat", "capture"):
        return 0
    damage = max(0, damage)
    for fraction, scene in (() if encounter["phase"] == "capture" else THRESHOLDS):
        if scene in encounter["completed"]:
            continue
        threshold = round(enemy.max_health * fraction)
        damage = min(damage, max(0, enemy.health - threshold))
        if enemy.health - damage <= threshold:
            encounter["pending"] = scene
        break
    if encounter["phase"] == "capture":
        if encounter["capture_round"] == 1:
            damage = min(damage, max(0, enemy.health - round(enemy.max_health * 0.20)))
        encounter["capture_damage"] += min(enemy.health, damage)
        if damage >= enemy.health:
            encounter["death_pending"] = True
            damage = max(0, enemy.health - 1)
    return damage
