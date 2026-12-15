from math import ceil
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from acts.act_three.abilities.warlock import (
    advance_warlock_curses, perform_warlock_curse, request_warlock_curse, request_warlock_demon_form,
)
from acts.act_three.abilities.warlock_madness import take_madness_turn
from acts.act_three.abilities.warlock_runes import (
    demon_attack_cost, demon_damage_multiplier, prepare_demon_attack, restore_eternal_form,
)
from acts.act_three.ability_scaling import magical_attack_damage_range
from acts.act_three.combat.attacks import perform_warlock_attack
from acts.act_three.presentation.warlock.rune_effects import (
    draw_demon_rune_aura, draw_madness_status, draw_warlock_rune_links,
)
from acts.act_three.rune_master.catalog import upgrade_choices
from acts.act_three.rune_master.selection import apply_rune
from acts.act_three.settings import WARLOCK_DEMON_FORM_DAMAGE_MULTIPLIER
from application.run_session import _create_registry
from game.persistence.state_codec import decode_state, encode_state
from systems.base_abilities import cast_mage_arcane_burst
from systems.player_combat import attack_enemy, resolve_enemy_defeat
from tests.check_act_three_runes import enemy, equip, state


def warlock(enemies=()):
    game = state("warlock", enemies)
    game.player.player_class = "mage"
    game.floor.stairs_column = game.floor.stairs_row = 1
    game.floor.trial_safe_cells = set()
    return game


class WarlockRuneChecks(unittest.TestCase):
    def setUp(self):
        for name in ("drop_from_monster", "try_spawn_enemy_after_death", "release_mimic_loot"):
            mocked = patch(f"systems.player_combat.{name}")
            mocked.start()
            self.addCleanup(mocked.stop)
        roll = patch("systems.player_combat.roll_player_damage", side_effect=lambda low, high: low)
        roll.start()
        self.addCleanup(roll.stop)

    def curse(self, game, target, rune):
        equip(game, "q", rune)
        self.assertTrue(request_warlock_curse(game))
        self.assertTrue(perform_warlock_curse(game, (target.column, target.row), 100))

    def transform(self, game, rune=None):
        if rune == "rune_of_eternal_form":
            card = next(card for card in upgrade_choices(game.player, "f") if card.id == rune)
            self.assertTrue(apply_rune(game, card, 100))
            return
        if rune:
            equip(game, "f", rune)
        self.assertTrue(request_warlock_demon_form(game, 100))

    def test_catalog_and_icons_are_ready(self):
        game = warlock()
        for slot in ("q", "f"):
            cards = upgrade_choices(game.player, slot)
            self.assertEqual(len(cards), 2)
            for card in cards:
                game = warlock()
                self.assertFalse(card.placeholder)
                self.assertTrue(apply_rune(game, card))
                self.assertTrue(all(Path(path).is_file() for path in card.icon_paths[:2]))

    def test_spreading_curse_transfers_remaining_duration_to_nearest_live_enemy(self):
        source, nearest, farther = enemy("source", 6, 5), enemy("nearest", 7, 6), enemy("farther", 9, 5)
        game = warlock([source, farther, nearest])
        self.curse(game, source, "rune_of_spreading_curse")
        source.curse_turns, source.health = 4, 0
        resolve_enemy_defeat(game, source)
        self.assertEqual((nearest.curse_turns, nearest.spreading_curse), (4, True))
        self.assertEqual(farther.curse_turns, 0)
        advance_warlock_curses(game)
        self.assertEqual(nearest.curse_turns, 4)
        advance_warlock_curses(game)
        self.assertEqual(nearest.curse_turns, 3)

    def test_spread_cannot_cross_walls_or_exceed_three_cells(self):
        source, far = enemy("source", 5, 5), enemy("far", 9, 5)
        wall_target = enemy("blocked", 5, 7)
        game = warlock([source, far, wall_target])
        self.curse(game, source, "rune_of_spreading_curse")
        game.floor.map[6] = "###########"
        source.health = 0
        resolve_enemy_defeat(game, source)
        self.assertEqual((far.curse_turns, wall_target.curse_turns), (0, 0))

    def test_madness_replaces_vulnerability(self):
        foe = enemy("target", 6, 5)
        game = warlock([foe])
        self.curse(game, foe, "rune_of_madness")
        self.assertEqual((foe.madness_turns, foe.curse_turns), (4, 0))
        attack_enemy(game, foe, 4, 4, 0)
        self.assertEqual(foe.health, 96)

    def test_elites_and_bosses_get_two_actions_of_madness(self):
        for kind, elite in (("goblin", True), ("warden", False), ("oracle", False), ("lantern_warden", False)):
            foe = enemy(kind, 6, 5)
            foe.type, foe.is_elite = kind, elite
            game = warlock([foe])
            self.curse(game, foe, "rune_of_madness")
            self.assertEqual(foe.madness_turns, 2)

    def test_madness_hits_allies_for_four_actions(self):
        source, victim = enemy("mad", 6, 5), enemy("ally", 7, 5)
        source.damage_by_mode = {"melee": ((2,), (1,))}
        game = warlock([source, victim])
        self.curse(game, source, "rune_of_madness")
        with patch("acts.act_three.abilities.warlock_madness.random.choice", return_value=(1, 0)):
            for _ in range(4):
                take_madness_turn(game, source)
        self.assertEqual((victim.health, source.madness_turns), (92, 0))

    def test_madness_can_strike_wall_or_empty_space(self):
        source, victim = enemy("mad", 6, 5), enemy("ally", 7, 5)
        game = warlock([source, victim])
        self.curse(game, source, "rune_of_madness")
        game.floor.map[4] = "###########"
        with patch("acts.act_three.abilities.warlock_madness.random.choice", return_value=(0, -1)):
            take_madness_turn(game, source)
        with patch("acts.act_three.abilities.warlock_madness.random.choice", return_value=(0, 1)):
            take_madness_turn(game, source)
        self.assertEqual((victim.health, game.player.health, source.madness_turns), (100, 40, 2))

    def test_madness_can_hit_the_hero(self):
        source = enemy("mad", 6, 5)
        source.damage_by_mode = {"melee": ((2,), (1,))}
        game = warlock([source])
        self.curse(game, source, "rune_of_madness")
        with patch("acts.act_three.abilities.warlock_madness.random.choice", return_value=(-1, 0)):
            take_madness_turn(game, source)
        self.assertEqual(game.player.health, 38)

    def test_shared_enemy_turn_runs_madness_instead_of_normal_ai(self):
        from game.state import FloorState
        from systems.enemy_turn import resolve_enemy_turn

        source, victim = enemy("mad", 6, 5), enemy("ally", 7, 5)
        source.damage_by_mode = {"melee": ((2,), (1,))}
        game = warlock([source, victim])
        self.curse(game, source, "rune_of_madness")
        game.floor = FloorState(map=game.floor.map, player_column=5, player_row=5,
                                enemies=[source, victim], chests=[], potions=[], stairs_column=1, stairs_row=1,
                                boss_door=None, boss_room=None, boss_columns=[], boss_emitters=[],
                                seal_boss_door_during_fight=False, boss_fight_started=False, presentation_act=3)
        with patch("acts.act_three.abilities.warlock_madness.random.choice", return_value=(1, 0)):
            resolve_enemy_turn(game, (5, 5), False, selected_enemy_id=id(source), run_prelude=False, run_postlude=False)
        self.assertEqual(victim.health, 98)
        self.assertEqual(source.madness_turns, 3)
        source.stun_turns = 1
        resolve_enemy_turn(game, (5, 5), False, selected_enemy_id=id(source), run_prelude=False, run_postlude=False)
        self.assertEqual((source.madness_turns, source.stun_turns, victim.health), (2, 0, 98))

    def test_base_demon_pays_once_per_attack_and_gets_one_damage_multiplier(self):
        foe = enemy("target", 6, 5)
        game = warlock([foe])
        self.transform(game)
        self.assertEqual(game.player.health, 40)
        base_damage, _ = magical_attack_damage_range(game.player)
        self.assertTrue(perform_warlock_attack(game, (6, 5), lambda *args: None))
        self.assertEqual(game.player.health, 39)
        self.assertEqual(100 - foe.health, ceil(base_damage * WARLOCK_DEMON_FORM_DAMAGE_MULTIPLIER))

    def test_area_attack_pays_once_for_all_targets(self):
        foes = [enemy("first", 6, 5), enemy("second", 7, 5)]
        game = warlock(foes)
        game.floor.stairs_column = game.floor.stairs_row = 1
        self.transform(game, "rune_of_blood_pact")
        game.player.directional_ability_aiming = True
        self.assertTrue(cast_mage_arcane_burst(game, (6, 5), lambda *args: None,
                                             effect_state=game.player.act_three.mage_arcane_burst,
                                             target_validator=lambda *args: True))
        self.assertEqual(game.player.health, 39)
        self.assertEqual(game.player.act_three.warlock_blood_attacks, 1)
        self.assertTrue(all(foe.health < 100 for foe in foes))

    def test_eternal_form_is_permanent_without_cost_or_kill_healing(self):
        foe = enemy("target", 6, 5, 1)
        game = warlock([foe])
        game.player.health = 10
        self.transform(game, "rune_of_eternal_form")
        self.assertEqual(demon_attack_cost(game.player), 0)
        self.assertEqual(demon_damage_multiplier(game.player), 1.4)
        self.assertTrue(perform_warlock_attack(game, (6, 5), lambda *args: None))
        self.assertEqual(game.player.health, 10)
        self.assertFalse(request_warlock_demon_form(game, 1000))
        blood = next(card for card in upgrade_choices(game.player, "f") if card.id == "rune_of_blood_pact")
        self.assertTrue(blood.placeholder)
        self.assertFalse(apply_rune(game, blood))
        self.assertTrue(game.player.warlock_demon_form_active)

    def test_blood_pact_does_not_require_activation_charges(self):
        game = warlock()
        equip(game, "f", "rune_of_blood_pact")
        with patch("acts.act_three.abilities.warlock.is_ability_slot_charged", return_value=False):
            self.assertTrue(request_warlock_demon_form(game, 100))

    def test_blood_pact_escalates_hp_cost_and_caps_damage_bonus(self):
        game = warlock()
        game.player.max_health = game.player.health = 1000
        self.transform(game, "rune_of_blood_pact")
        costs = []
        for index in range(15):
            costs.append(demon_attack_cost(game.player))
            self.assertTrue(prepare_demon_attack(game))
            self.assertAlmostEqual(demon_damage_multiplier(game.player), min(3, 1.75 + index * 0.15))
        self.assertEqual(costs[:9], [1, 1, 1, 2, 2, 2, 3, 3, 3])

    def test_lethal_hp_cost_refuses_attack_without_spending_turn_or_damage(self):
        foe = enemy("target", 6, 5)
        game = warlock([foe])
        self.transform(game, "rune_of_blood_pact")
        game.player.health = 1
        self.assertFalse(perform_warlock_attack(game, (6, 5), lambda *args: None))
        self.assertEqual((game.player.health, foe.health, game.player.act_three.warlock_blood_attacks), (1, 100, 0))

    def test_kill_healing_is_applied_once(self):
        for rune, expected in ((None, 8), ("rune_of_blood_pact", 16)):
            foe = enemy("target", 6, 5, 1)
            game = warlock([foe])
            game.player.health = 5
            self.transform(game, rune)
            self.assertTrue(perform_warlock_attack(game, (6, 5), lambda *args: None))
            resolve_enemy_defeat(game, foe)
            self.assertEqual(game.player.health, expected)

    def test_leaving_blood_form_resets_escalation(self):
        game = warlock()
        self.transform(game, "rune_of_blood_pact")
        game.player.act_three.warlock_blood_attacks = 9
        self.assertTrue(request_warlock_demon_form(game, 1000))
        self.assertFalse(game.player.warlock_demon_form_active)
        self.assertTrue(request_warlock_demon_form(game, 2000))
        self.assertEqual(demon_attack_cost(game.player), 1)
        self.assertEqual(demon_damage_multiplier(game.player), 1.75)

    def test_eternal_binding_survives_save_and_restore(self):
        game = warlock()
        self.transform(game, "rune_of_eternal_form")
        registry = _create_registry()
        restored = decode_state(encode_state(game.player, registry, lambda item: None), registry, lambda item: None)
        restored.warlock_demon_form_active = False
        restore_eternal_form(restored)
        self.assertTrue(restored.warlock_demon_form_active)
        self.assertTrue(restored.act_three.warlock_eternal_bound)

    def test_choosing_eternal_form_transforms_immediately_without_charge(self):
        game = warlock()
        card = next(card for card in upgrade_choices(game.player, "f") if card.id == "rune_of_eternal_form")
        game.player.debug_unlimited_abilities = False
        with patch("acts.act_three.rune_master.selection.is_ability_slot_unlocked", return_value=True):
            self.assertTrue(apply_rune(game, card, 500))
        self.assertTrue(game.player.warlock_demon_form_active)
        self.assertTrue(game.player.act_three.warlock_eternal_bound)
        self.assertEqual(game.player.warlock_demon_form_started_at, 500)
        self.assertEqual(game.player.health, 40)
        self.assertEqual(game.player.ability_slot_charges["f"], 0)

    def test_previously_selected_eternal_rune_binds_on_load(self):
        game = warlock()
        equip(game, "f", "rune_of_eternal_form")
        restore_eternal_form(game.player)
        self.assertTrue(game.player.warlock_demon_form_active)
        self.assertTrue(game.player.act_three.warlock_eternal_bound)

    def test_curse_and_madness_enemy_state_survives_save(self):
        cursed, maddened = enemy("cursed", 6, 5), enemy("mad", 7, 5)
        game = warlock([cursed, maddened])
        self.curse(game, cursed, "rune_of_spreading_curse")
        self.curse(game, maddened, "rune_of_madness")
        self.assertGreater(cursed.curse_turns, 0)
        self.assertGreater(maddened.madness_turns, 0)
        registry = _create_registry()
        saved = encode_state([cursed, maddened], registry, lambda item: None)
        restored = decode_state(saved, registry, lambda item: None)
        self.assertTrue(restored[0].spreading_curse)
        self.assertEqual(restored[0].curse_turns, cursed.curse_turns)
        self.assertEqual((restored[1].madness_turns, restored[1].curse_turns), (maddened.madness_turns, 0))

    def test_rune_effects_render_without_display(self):
        surface = pygame.Surface((800, 600), pygame.SRCALPHA)
        game = warlock()
        for rune in ("rune_of_eternal_form", "rune_of_blood_pact"):
            game.player.act_three.warlock_demon_rune = rune
            game.player.act_three.warlock_blood_attacks = 6
            for now in (100, 330, 900):
                surface.fill((0, 0, 0, 0))
                self.assertTrue(draw_demon_rune_aura(surface, game.player, (300, 300), now))
                self.assertGreater(surface.get_bounding_rect().width, 0)
        game.player.act_three.warlock_curse_transfers = [(3, 3, 4, 4, 100)]
        game.player.act_three.warlock_madness_attacks = [(4, 4, 5, 4, 100)]
        draw_warlock_rune_links(surface, game.player, (300, 300), 0, 0, 300)
        draw_madness_status(surface, (300, 300), 1, 300, 4)


if __name__ == "__main__":
    unittest.main()
