from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from acts.act_three.abilities.charges import charge_subclass_abilities, get_act_three_ability_charge_state
from acts.act_three.abilities.progression import is_ability_slot_unlocked, unlock_ability_slot
from acts.act_three.abilities.unlocks import unlock_ultimate_after_boss
from acts.act_three.ability_scaling import magical_attack_damage_range
from acts.act_three.attributes import advance_chance
from acts.act_three.combat.damage import scaled_attack_damage
from acts.act_three.combat.paladin import add_paladin_block_chance
from acts.act_three.enemies.balance import act_three_enemy_config
from acts.act_three.enemies.confessor.behavior import take_turn as take_confessor_turn
from acts.act_three.enemies.confessor.scenes import finish as finish_confessor_scene
from acts.act_three.equipment import apply_armor_bonus, equipment_rank_bonus
from acts.act_three.progression import (
    confirm_act_three_attribute_upgrades,
    get_act_three_attribute_preview,
    queue_act_three_attribute_upgrade,
)
from acts.act_two.abilities import ability_charge_required
from game.attributes import PlayerStatChanges, apply_player_stat_changes
from game.factories import create_floor_state
from game.floor_identity import tower_floor_number
from game.progression import apply_attribute_upgrade, can_upgrade_attribute, grant_experience, upgrade_attribute
from game.state import GameState, PlayerState
from levels import FLOOR_CONFIGS
from systems.player_combat import attack_enemy, resolve_enemy_defeat


PARENTS = {
    "assassin": "rogue", "archer": "rogue", "berserker": "warrior",
    "paladin": "warrior", "warlock": "mage", "summoner": "mage",
}


def player(subclass="assassin"):
    return PlayerState(30, 20, 6, 8, player_class=PARENTS[subclass], subclass=subclass)


class ActThreeBalanceChecks(unittest.TestCase):
    def test_all_subclasses_can_invest_past_rank_ten(self):
        for subclass in PARENTS:
            for attribute in ("valor", "instinct", "will", "fortitude"):
                with self.subTest(subclass=subclass, attribute=attribute):
                    hero = player(subclass)
                    hero.attribute_ranks[attribute] = 10
                    hero.attribute_points = 1
                    self.assertTrue(can_upgrade_attribute(hero, attribute))
                    self.assertTrue(apply_attribute_upgrade(hero, attribute))
                    self.assertEqual(hero.attribute_ranks[attribute], 11)

    def test_act_two_retains_rank_and_combat_stat_limits(self):
        hero = PlayerState(30, 20, 6, 8, player_class="rogue")
        hero.attribute_ranks["instinct"] = 10
        hero.attribute_points = 3
        self.assertFalse(can_upgrade_attribute(hero, "instinct"))
        self.assertFalse(apply_attribute_upgrade(hero, "instinct"))
        apply_player_stat_changes(hero, PlayerStatChanges(
            crit_chance=2, dodge_chance=2, critical_damage_multiplier=2,
        ))
        self.assertEqual((hero.crit_chance, hero.dodge_chance, hero.critical_damage_multiplier), (0.45, 0.35, 2.75))
        grant_experience(hero, 5)
        self.assertEqual(hero.attribute_points, 4)

    def test_chance_growth_is_positive_diminishing_and_order_independent(self):
        for dodge, start, ceiling in ((False, 0.45, 0.75), (True, 0.35, 0.60)):
            first = advance_chance(start, 0.04, dodge=dodge)
            second = advance_chance(first, 0.04, dodge=dodge)
            self.assertGreater(first, start)
            self.assertGreater(second, first)
            self.assertLess(second - first, first - start)
            self.assertLess(second, ceiling)
            self.assertAlmostEqual(second, advance_chance(start, 0.08, dodge=dodge))

    def test_critical_damage_can_grow_past_old_limit(self):
        hero = player()
        hero.critical_damage_multiplier = 2.75
        apply_attribute_upgrade(hero, "valor")
        self.assertAlmostEqual(hero.critical_damage_multiplier, 2.8)

    def test_preview_and_confirmation_agree_without_free_healing(self):
        hero = player()
        hero.attribute_points = 2
        hero.attribute_ranks["fortitude"] = 10
        self.assertTrue(queue_act_three_attribute_upgrade(hero, "fortitude"))
        self.assertTrue(queue_act_three_attribute_upgrade(hero, "fortitude"))
        preview = get_act_three_attribute_preview(hero)
        self.assertEqual((hero.max_health, hero.attribute_ranks["fortitude"]), (30, 10))
        self.assertTrue(confirm_act_three_attribute_upgrades(hero))
        self.assertEqual((hero.max_health, hero.health, hero.attribute_points), (34, 20, 0))
        self.assertEqual(hero.attribute_ranks, preview.attribute_ranks)
        self.assertAlmostEqual(hero.dodge_chance, preview.dodge_chance)

    def test_final_stats_match_across_investment_orders(self):
        upgrades = ("will", "valor", "instinct", "fortitude", "valor", "instinct", "will")
        for subclass in PARENTS:
            with self.subTest(subclass=subclass):
                first = player(subclass)
                second = player(subclass)
                for hero, order in ((first, upgrades), (second, reversed(upgrades))):
                    hero.attribute_points = len(upgrades)
                    hero.attribute_ranks.update(valor=10, instinct=10, will=10, fortitude=10)
                    hero.crit_chance = 0.45
                    hero.dodge_chance = 0.35
                    for attribute in order:
                        self.assertTrue(upgrade_attribute(hero, attribute))
                    self.assertEqual(hero.attribute_points, 0)
                    self.assertEqual(hero.health, 20)
                self.assertEqual(first.attribute_ranks, second.attribute_ranks)
                self.assertEqual(first.max_health, second.max_health)
                self.assertEqual((first.damage_min, first.damage_max), (second.damage_min, second.damage_max))
                for stat in ("crit_chance", "dodge_chance", "critical_damage_multiplier"):
                    self.assertAlmostEqual(getattr(first, stat), getattr(second, stat))

    def test_glass_heart_keeps_its_percentage_cost_after_investment(self):
        hero = player()
        hero.max_health = 18
        hero.health = 10
        hero.act_two.bloody_pact_id = "glass_heart"
        hero.act_two.bloody_pact_health_penalty = 6
        apply_attribute_upgrade(hero, "fortitude")
        self.assertEqual((hero.max_health, hero.health, hero.act_two.bloody_pact_health_penalty), (19, 10, 7))

    def test_one_attribute_point_per_level_before_and_after_awakening(self):
        for subclass in (None, *PARENTS):
            with self.subTest(subclass=subclass):
                hero = PlayerState(30, 20, 6, 8, player_class="rogue") if subclass is None else player(subclass)
                hero.attribute_points = 3
                for experience in (1, 12, 1000):
                    old_level = hero.level
                    old_points = hero.attribute_points
                    levels = grant_experience(hero, experience)
                    self.assertEqual(hero.level - old_level, levels)
                    self.assertEqual(hero.attribute_points - old_points, levels)
                    self.assertFalse(is_ability_slot_unlocked(hero, "f"))
                    self.assertFalse(is_ability_slot_unlocked(hero, "q"))
                self.assertGreater(levels, 1)

    def test_confessor_on_floor_eleven_grants_ultimate_once(self):
        index = next(i for i, config in enumerate(FLOOR_CONFIGS) if config.get("confessor_arena"))
        self.assertEqual(tower_floor_number(index), 11)
        for subclass in PARENTS:
            with self.subTest(subclass=subclass):
                hero = player(subclass)
                floor = create_floor_state(index)
                state = GameState(index, floor, hero, [])
                boss = next(enemy for enemy in floor.enemies if enemy.type == "confessor")
                self.assertFalse(unlock_ultimate_after_boss(state, boss))
                ordinary = SimpleNamespace(type="goblin", health=0, is_summoned=False)
                self.assertFalse(unlock_ultimate_after_boss(state, ordinary))
                self.assertFalse(is_ability_slot_unlocked(hero, "f"))
                floor.confessor_encounter.update(phase="capture", capture_round=2)
                boss.health = 2
                attack_enemy(state, boss, 10, 10, 0, grant_ability_charge=False)
                self.assertTrue(floor.confessor_encounter["death_pending"])
                self.assertFalse(is_ability_slot_unlocked(hero, "f"))
                take_confessor_turn(state, boss)
                self.assertEqual(floor.confessor_encounter["scene"], "release")
                finish_confessor_scene(state, 100)
                self.assertEqual(boss.health, 0)
                self.assertTrue(is_ability_slot_unlocked(hero, "f"))
                charge, required = get_act_three_ability_charge_state(hero, "f")
                self.assertEqual(charge, required)
                points = hero.attribute_points
                experience = hero.experience
                log_length = len(state.combat_log)
                resolve_enemy_defeat(state, boss)
                self.assertEqual((hero.attribute_points, hero.experience), (points, experience))
                self.assertEqual(len(state.combat_log), log_length)

    def test_glass_heart_preview_does_not_change_real_penalty(self):
        hero = player()
        hero.max_health = 18
        hero.health = 10
        hero.attribute_points = 1
        hero.act_two.bloody_pact_id = "glass_heart"
        hero.act_two.bloody_pact_health_penalty = 6
        queue_act_three_attribute_upgrade(hero, "fortitude")
        preview = get_act_three_attribute_preview(hero)
        self.assertEqual(preview.act_two.bloody_pact_health_penalty, 7)
        self.assertEqual((hero.max_health, hero.act_two.bloody_pact_health_penalty), (18, 6))

    def test_q_unlock_charges_real_counter_and_cannot_refill_repeatedly(self):
        for subclass in PARENTS:
            with self.subTest(subclass=subclass):
                hero = player(subclass)
                unlock_ability_slot(hero, "q")
                charge, required = get_act_three_ability_charge_state(hero, "q")
                self.assertEqual(charge, required)
                hero.teleport_charge = 0
                if subclass == "assassin":
                    unlock_ability_slot(hero, "q")
                    self.assertEqual(hero.teleport_charge, 0)

    def test_one_charge_per_hit_ignores_legacy_mastery_for_charge_based_subclasses(self):
        for subclass in (name for name in PARENTS if name != "warlock"):
            with self.subTest(subclass=subclass):
                hero = player(subclass)
                hero.unlocked_ability_slots.add("q")
                hero.act_three.__dict__["mastery_rank"] = 5
                charge_subclass_abilities(hero)
                self.assertEqual(get_act_three_ability_charge_state(hero, "q")[0], 1.0)
                self.assertEqual(ability_charge_required(hero), 4)
                hero.act_two.bloody_pact_id = "broken_seal"
                self.assertEqual(ability_charge_required(hero), 2)

    def test_warlock_blood_magic_does_not_accumulate_hit_charges(self):
        hero = player("warlock")
        hero.unlocked_ability_slots.update(("q", "f"))
        initial_charges = hero.ability_slot_charges.copy()
        charge_subclass_abilities(hero)
        self.assertEqual(hero.ability_slot_charges, initial_charges)
        self.assertEqual(ability_charge_required(hero), 0)
        hero.act_two.bloody_pact_id = "broken_seal"
        self.assertEqual(ability_charge_required(hero), 0)

    def test_mages_do_not_gain_valor_damage_above_old_cap(self):
        hero = player("warlock")
        hero.damage_min = hero.damage_max = 16
        hero.attribute_ranks.update(valor=12, will=10)
        self.assertEqual(magical_attack_damage_range(hero), (15, 15))

    def test_damage_rounds_once_and_companions_share_weapon_and_glass_heart(self):
        hero = player("archer")
        hero.weapon_rank = 1
        hero.critical_damage_multiplier = 2.75
        hero.act_two.bloody_pact_id = "glass_heart"
        target = SimpleNamespace(curse_turns=0)
        self.assertEqual(scaled_attack_damage(hero, target, 3, True, "hero"), 14)
        for attacker in ("familiar", "greater_manifestation"):
            self.assertEqual(scaled_attack_damage(hero, target, 3, False, attacker), 5)

    def test_tower_shield_and_armor_leave_meaningful_damage(self):
        hero = player("paladin")
        hero.act_three.ability_runes["q"] = "rune_of_tower_shield"
        self.assertAlmostEqual(add_paladin_block_chance(hero, 0.25), 0.65)
        hero.armor_rank = 3
        self.assertEqual(equipment_rank_bonus(3, armor=True), 21)
        self.assertEqual(apply_armor_bonus(hero, 10), 8)

    def test_enemy_depth_growth_is_fixed_and_does_not_mutate_previous_floor(self):
        first = act_three_enemy_config("brute", 2)
        later = act_three_enemy_config("brute", 3)
        self.assertEqual((first["max_health"], later["max_health"]), (30, 34))
        self.assertEqual(first["damage_by_mode"]["cleave"][0], (7, 9))
        self.assertEqual(later["damage_by_mode"]["cleave"][0], (8, 10))
        self.assertEqual(act_three_enemy_config("brute", 2)["max_health"], 30)


if __name__ == "__main__":
    unittest.main()
