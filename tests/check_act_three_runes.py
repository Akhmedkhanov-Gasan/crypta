from pathlib import Path
from math import ceil
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from acts.act_three.abilities.assassin import is_valid_assassin_teleport_target, select_assassin_ultimate_target
from acts.act_three.abilities.archer_piercing_shot import perform_archer_piercing_shot
from acts.act_three.abilities.killing_spree_runes import advance_killing_spree
from acts.act_three.abilities.mirror_actions import queue_mirror_action
from acts.act_three.abilities.phantom_retinue import advance_phantom_retinue, summon_phantom_retinue
from acts.act_three.abilities.shadow_step_runes import resolve_shadow_step_rune
from acts.act_three.ability_scaling import archer_shot_damage_range, basic_attack_damage_range
from acts.act_three.rune_master.catalog import available_abilities, upgrade_choices
from acts.act_three.rune_master.definitions import (
    EMERALD_DAMAGE_MULTIPLIER, EXECUTIONER_DAMAGE_MULTIPLIER,
    MIRROR_DAMAGE_MULTIPLIER, SPLITFANG_DAMAGE_MULTIPLIER,
)
from acts.act_three.rune_master.runtime import advance_menu, open_menu, return_to_abilities
from acts.act_three.rune_master.selection import apply_rune
from acts.act_three.rune_master.state import RuneCard
from acts.act_three.settings import ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER
from application.run_session import _create_registry
from game.persistence.state_codec import encode_state, decode_state
from game.state import EnemyState, GameState, PlayerState
from acts.act_three.combat.attacks import perform_archer_attack
from systems.base_abilities import request_class_ability, AbilityRequestResult


def enemy(name, x, y, health=100):
    return EnemyState(
        type="goblin", name=name, column=x, row=y, health=health, max_health=health,
        aggro_radius=5, wander_chance=0, move_every=1, attack_kind="melee",
        attack_range=1, damage_by_mode={}, color=(0, 0, 0), sleeping_color=(0, 0, 0),
        retreat_jump_chance=0,
    )


def state(subclass="assassin", enemies=()):
    player = PlayerState(40, 40, 4, 4, player_class="rogue", subclass=subclass)
    player.debug_unlimited_abilities = True
    player.act_three.rune_trial_quest["rewarded"] = True
    floor = SimpleNamespace(
        map=["###########"] + ["#.........#"] * 9 + ["###########"],
        player_column=5, player_row=5, visible_cells={(x, y) for x in range(1, 10) for y in range(1, 10)},
        enemies=list(enemies), barriers=set(), chests=[], breakable_crates=[],
        act_three_npcs=[], presentation_act=3, act_three_revisit=None, rune_trial=None,
    )
    return GameState(0, floor, player, [])


def equip(game, slot, identifier):
    game.player.act_three.ability_runes[slot] = identifier


class RuneChecks(unittest.TestCase):
    def setUp(self):
        self.roll = patch("systems.player_combat.roll_player_damage", side_effect=lambda low, high: low)
        self.roll.start()
        self.addCleanup(self.roll.stop)
        for module in ("killing_spree_runes", "archer_piercing_shot", "piercing_runes", "mirror_actions"):
            reward = patch(f"acts.act_three.abilities.{module}.resolve_enemy_defeat")
            reward.start()
            self.addCleanup(reward.stop)

    def test_displacement_requires_rune_and_rejects_large_enemies(self):
        foe = enemy("target", 7, 5)
        game = state(enemies=[foe])
        game.player.teleport_aiming = True
        self.assertFalse(is_valid_assassin_teleport_target(game, 7, 5))
        equip(game, "q", "rune_of_displacement")
        self.assertTrue(is_valid_assassin_teleport_target(game, 7, 5))
        resolve_shadow_step_rune(game, (5, 5), (7, 5), 100)
        self.assertEqual((foe.column, foe.row, foe.stun_turns), (5, 5, 1))
        foe.column, foe.row, foe.footprint_width = 7, 5, 2
        self.assertFalse(is_valid_assassin_teleport_target(game, 7, 5))

    def test_doppelganger_gives_two_turns_without_shortening_existing_invisibility(self):
        game = state()
        equip(game, "q", "rune_of_the_doppelganger")
        resolve_shadow_step_rune(game, (5, 5), (6, 5), 100)
        self.assertEqual(game.player.invisibility_turns, 2)
        self.assertTrue(game.player.veil_triggered_this_turn)
        game.player.invisibility_turns = 5
        resolve_shadow_step_rune(game, (5, 5), (6, 5), 100)
        self.assertEqual(game.player.invisibility_turns, 5)

    def test_carnage_adds_two_real_neighbor_hits_and_never_resolves_twice(self):
        first, neighbor = enemy("first", 6, 5, 1), enemy("neighbor", 7, 5)
        game = state(enemies=[first, neighbor])
        equip(game, "f", "rune_of_carnage")
        player = game.player
        player.ultimate_targets = ["first"]
        player.ultimate_visual_variants = [0]
        player.ultimate_origin = (5, 5)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        self.assertEqual(player.ultimate_targets, ["first", "neighbor", "neighbor"])
        hit_damage = ceil(player.damage_min * ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER)
        self.assertEqual(neighbor.health, 100 - 2 * hit_damage)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        self.assertEqual(neighbor.health, 100 - 2 * hit_damage)

    def test_executioner_marks_one_enemy_five_times_and_increases_damage(self):
        foe = enemy("target", 6, 5)
        game = state(enemies=[foe])
        equip(game, "f", "rune_of_the_executioner")
        game.player.ultimate_aiming = True
        self.assertTrue(select_assassin_ultimate_target(game, "target", 10))
        self.assertEqual(game.player.ultimate_targets, ["target"] * 5)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        hit_damage = ceil(game.player.damage_min * ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER * EXECUTIONER_DAMAGE_MULTIPLIER)
        self.assertEqual(foe.health, 100 - 5 * hit_damage)

    def test_emerald_damage_and_stun(self):
        foe = enemy("target", 7, 5)
        game = state("archer", [foe])
        equip(game, "q", "rune_of_emerald_piercing_shot")
        self.assertTrue(perform_archer_piercing_shot(game, (7, 5), 100, lambda *args: None))
        base_damage, _ = archer_shot_damage_range(game.player)
        self.assertEqual((100 - foe.health, foe.stun_turns), (ceil(base_damage * EMERALD_DAMAGE_MULTIPLIER), 1))

    def test_splitfang_hits_two_additional_distinct_enemies(self):
        foes = [enemy("first", 7, 5), enemy("above", 7, 4), enemy("below", 7, 6), enemy("spare", 8, 7)]
        game = state("archer", foes)
        equip(game, "q", "rune_of_splitfang_arrow")
        self.assertTrue(perform_archer_piercing_shot(game, (7, 5), 100, lambda *args: None))
        base_damage, _ = archer_shot_damage_range(game.player)
        branch_damage = ceil(base_damage * SPLITFANG_DAMAGE_MULTIPLIER)
        self.assertEqual([100 - foe.health for foe in foes], [base_damage, branch_damage, branch_damage, 0])
        self.assertEqual(len(game.player.act_three.archer_rune_projectiles), 2)

    def test_ordinary_piercing_shot_has_no_rune_bonus(self):
        foe = enemy("target", 7, 5)
        game = state("archer", [foe])
        self.assertTrue(perform_archer_piercing_shot(game, (7, 5), 100, lambda *args: None))
        base_damage, _ = archer_shot_damage_range(game.player)
        self.assertEqual((100 - foe.health, foe.stun_turns), (base_damage, 0))

    def test_splitfang_replaces_continued_piercing_with_two_branches(self):
        foes = [enemy("first", 7, 5), enemy("second", 8, 5), enemy("above", 7, 4)]
        game = state("archer", foes)
        equip(game, "q", "rune_of_splitfang_arrow")
        perform_archer_piercing_shot(game, (7, 5), 100, lambda *args: None)
        base_damage, _ = archer_shot_damage_range(game.player)
        branch_damage = ceil(base_damage * SPLITFANG_DAMAGE_MULTIPLIER)
        self.assertEqual([100 - foe.health for foe in foes], [base_damage, branch_damage, branch_damage])
        self.assertEqual(game.player.archer_piercing_effect_target, (7, 5))

    def test_spectral_archers_spawn_three_with_six_shots(self):
        game = state("archer")
        equip(game, "f", "rune_of_spectral_archers")
        self.assertTrue(summon_phantom_retinue(game))
        self.assertEqual([ghost.shots_remaining for ghost in game.player.act_three.archer_phantoms], [6, 6, 6])

    def test_mirror_never_fires_automatically(self):
        game = state("archer", [enemy("target", 7, 5)])
        equip(game, "f", "rune_of_phantom_archer")
        self.assertTrue(summon_phantom_retinue(game))
        ghost = game.player.act_three.archer_phantoms[0]
        ghost.position = (4, 5)
        advance_phantom_retinue(game)
        self.assertTrue(ghost.mirror)
        self.assertEqual(ghost.shots_remaining, 12)
        self.assertFalse(ghost.attack_animations)
        self.assertEqual(game.floor.enemies[0].health, 100)

    def test_mirror_consumes_one_action_per_basic_invisibility_and_piercing(self):
        foe = enemy("target", 7, 5)
        game = state("archer", [foe])
        equip(game, "f", "rune_of_phantom_archer")
        summon_phantom_retinue(game)
        ghost = game.player.act_three.archer_phantoms[0]
        ghost.position = (3, 5)
        queue_mirror_action(game, "basic", (7, 5), 100)
        advance_phantom_retinue(game)
        basic_damage, _ = basic_attack_damage_range(game.player)
        echoed_basic_damage = ceil(basic_damage * MIRROR_DAMAGE_MULTIPLIER)
        self.assertEqual((ghost.shots_remaining, 100 - foe.health), (11, echoed_basic_damage))
        game.player.invisibility_turns = 3
        queue_mirror_action(game, "invisibility", None, 100)
        advance_phantom_retinue(game)
        self.assertEqual((ghost.shots_remaining, ghost.invisibility_turns), (10, 3))
        queue_mirror_action(game, "piercing", (7, 5), 100)
        advance_phantom_retinue(game)
        piercing_damage, _ = archer_shot_damage_range(game.player)
        echoed_piercing_damage = ceil(piercing_damage * MIRROR_DAMAGE_MULTIPLIER * game.player.critical_damage_multiplier)
        self.assertEqual((ghost.shots_remaining, ghost.invisibility_turns), (9, 0))
        self.assertEqual(100 - foe.health, echoed_basic_damage + echoed_piercing_damage)
        self.assertFalse(game.player.act_three.archer_mirror_actions)
        self.assertFalse(game.player.archer_barrage_pending_hits)

    def test_real_basic_attack_queues_one_mirror_action(self):
        foe = enemy("target", 7, 5)
        game = state("archer", [foe])
        equip(game, "f", "rune_of_phantom_archer")
        summon_phantom_retinue(game)
        ghost = game.player.act_three.archer_phantoms[0]
        ghost.position = (3, 5)
        self.assertTrue(perform_archer_attack(game, (7, 5), lambda *args: None))
        health_after_basic = foe.health
        advance_phantom_retinue(game)
        basic_damage, _ = basic_attack_damage_range(game.player)
        health_after_echo = health_after_basic - ceil(basic_damage * MIRROR_DAMAGE_MULTIPLIER)
        self.assertEqual((ghost.shots_remaining, foe.health), (11, health_after_echo))
        advance_phantom_retinue(game)
        self.assertEqual((ghost.shots_remaining, foe.health), (11, health_after_echo))

    def test_real_invisibility_is_echoed(self):
        game = state("archer")
        equip(game, "f", "rune_of_phantom_archer")
        summon_phantom_retinue(game)
        self.assertEqual(request_class_ability(game), AbilityRequestResult.ROGUE_ACTIVATED)
        advance_phantom_retinue(game)
        ghost = game.player.act_three.archer_phantoms[0]
        self.assertEqual(ghost.shots_remaining, 11)
        self.assertEqual(ghost.invisibility_turns, game.player.invisibility_turns)

    def test_mirror_expires_after_twelve_actions(self):
        game = state("archer")
        equip(game, "f", "rune_of_phantom_archer")
        summon_phantom_retinue(game)
        ghost = game.player.act_three.archer_phantoms[0]
        for _ in range(12):
            game.player.invisibility_turns = 3
            queue_mirror_action(game, "invisibility", None, 100)
            advance_phantom_retinue(game)
        self.assertEqual(ghost.shots_remaining, 0)
        self.assertGreaterEqual(ghost.expired_at, 0)
        queue_mirror_action(game, "basic", (7, 5), 100)
        self.assertFalse(game.player.act_three.archer_mirror_actions)

    def test_mirror_follows_player_movement_without_spending_actions(self):
        game = state("archer")
        equip(game, "f", "rune_of_phantom_archer")
        summon_phantom_retinue(game)
        ghost = game.player.act_three.archer_phantoms[0]
        ghost.position = (3, 5)
        game.floor.player_column = 6
        advance_phantom_retinue(game, (5, 5))
        self.assertEqual(ghost.position, (4, 5))
        self.assertEqual(ghost.shots_remaining, 12)

    def test_splitfang_does_not_seek_through_walls(self):
        foes = [enemy("first", 7, 5), enemy("hidden", 7, 3)]
        game = state("archer", foes)
        game.floor.map[4] = "#......#..#"
        equip(game, "q", "rune_of_splitfang_arrow")
        perform_archer_piercing_shot(game, (7, 5), 100, lambda *args: None)
        self.assertEqual(foes[1].health, 100)

    def test_equipped_runes_update_hud_icon_keys(self):
        from acts.act_three.abilities.catalog import get_ability_definition
        from acts.act_three.presentation.ability_assets import ability_icon_key, ACT_THREE_ABILITY_ICON_PATHS

        for subclass in ("assassin", "archer"):
            game = state(subclass)
            for slot in ("q", "f"):
                for card in upgrade_choices(game.player, slot):
                    self.assertTrue(apply_rune(game, card))
                    key = ability_icon_key(game.player, get_ability_definition(subclass, slot))
                    self.assertEqual(key, f"act_three_{subclass}_{card.id}")
                    self.assertTrue(ACT_THREE_ABILITY_ICON_PATHS[key].is_file())

    def test_confirmation_of_inherited_rune_uses_existing_combat_field(self):
        game = state()
        game.player.selected_rune_id = "rune_of_the_veil"
        card = next(card for card in upgrade_choices(game.player, "e") if card.id == "rune_of_cruelty")
        self.assertTrue(apply_rune(game, card))
        self.assertEqual(game.player.selected_rune_id, "rune_of_cruelty")

    def test_carnage_adds_only_two_strikes_across_multiple_kills(self):
        foes = [enemy("first", 6, 5, 1), enemy("second", 7, 5, 1),
                enemy("third", 8, 5, 1), enemy("survivor", 9, 5)]
        game = state(enemies=foes)
        equip(game, "f", "rune_of_carnage")
        game.player.ultimate_targets = ["first"] * 5
        game.player.ultimate_visual_variants = [0] * 5
        game.player.ultimate_origin = (5, 5)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        self.assertEqual(len(game.player.ultimate_targets), 7)
        self.assertEqual(game.player.ultimate_resolved_strikes, 7)
        hit_damage = ceil(game.player.damage_min * ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER)
        self.assertEqual(foes[-1].health, 100 - 4 * hit_damage)
        self.assertEqual(game.player.ultimate_targets, ["first", "second", "third"] + ["survivor"] * 4)

    def test_carnage_retargets_remaining_hits_at_four_cells(self):
        first, neighbor = enemy("first", 6, 5, 1), enemy("neighbor", 1, 5)
        game = state(enemies=[first, neighbor])
        equip(game, "f", "rune_of_carnage")
        game.player.ultimate_targets = ["first"] * 5
        game.player.ultimate_visual_variants = [0] * 5
        game.player.ultimate_origin = (5, 5)
        from acts.act_three.settings import ASSASSIN_ULTIMATE_PRELUDE_MS, ASSASSIN_ULTIMATE_STEP_MS

        now = ASSASSIN_ULTIMATE_PRELUDE_MS + int(ASSASSIN_ULTIMATE_STEP_MS * 0.72) + 1
        advance_killing_spree(game, lambda *args: None, now)
        self.assertEqual(game.player.ultimate_resolved_strikes, 1)
        self.assertEqual(game.player.ultimate_targets[1:], ["neighbor"] * 6)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        hit_damage = ceil(game.player.damage_min * ASSASSIN_ULTIMATE_DAMAGE_MULTIPLIER)
        self.assertEqual(neighbor.health, 100 - 6 * hit_damage)

    def test_carnage_finishes_when_no_living_target_is_in_range(self):
        first, far = enemy("first", 7, 5, 1), enemy("far", 1, 5)
        game = state(enemies=[first, far])
        equip(game, "f", "rune_of_carnage")
        game.player.ultimate_targets = ["first"] * 5
        game.player.ultimate_visual_variants = [0] * 5
        game.player.ultimate_origin = (6, 5)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        self.assertEqual(game.player.ultimate_targets, ["first"])
        self.assertEqual(game.player.ultimate_resolved_strikes, 1)
        self.assertEqual(far.health, 100)

    def test_executioner_never_jumps_to_another_enemy_after_kill(self):
        first, neighbor = enemy("first", 6, 5, 1), enemy("neighbor", 7, 5)
        game = state(enemies=[first, neighbor])
        equip(game, "f", "rune_of_the_executioner")
        game.player.ultimate_aiming = True
        select_assassin_ultimate_target(game, "first", 1)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        self.assertEqual(game.player.ultimate_targets, ["first"])
        self.assertEqual(neighbor.health, 100)

    def test_ordinary_spree_retargets_without_adding_carnage_strikes(self):
        first, neighbor = enemy("first", 6, 5, 1), enemy("neighbor", 7, 5)
        game = state(enemies=[first, neighbor])
        game.player.ultimate_targets = ["first"] * 5
        game.player.ultimate_visual_variants = [0] * 5
        game.player.ultimate_origin = (5, 5)
        advance_killing_spree(game, lambda *args: None, 10000, finish=True)
        self.assertEqual(game.player.ultimate_targets, ["first"] + ["neighbor"] * 4)
        self.assertEqual(game.player.ultimate_resolved_strikes, 5)
        self.assertFalse(game.player.ultimate_bonus_strikes_awarded)

    def test_confirmation_applies_and_reopening_restores_rune(self):
        game = state()
        open_menu(game, 0)
        menu = game.act_three.rune_menu
        menu.phase, menu.page = "idle", "choices"
        menu.choices = upgrade_choices(game.player, "q")
        menu.selected_choice = 0
        return_to_abilities(game, 100, confirm=True)
        advance_menu(game, 2000)
        self.assertEqual(game.player.act_three.ability_runes["q"], menu.choices[0].id)
        open_menu(game, 2100)
        self.assertIn(menu.choices[0].id, [card.id for card in game.act_three.rune_menu.abilities])

    def test_wrong_class_and_placeholders_cannot_be_equipped(self):
        game = state()
        wrong = RuneCard("rune_of_phantom_archer", "f", "", "")
        self.assertFalse(apply_rune(game, wrong))
        self.assertFalse(apply_rune(game, RuneCard("placeholder", "q", "", "", placeholder=True)))

    def test_runes_and_mirror_budget_survive_real_save_codec(self):
        game = state("archer")
        equip(game, "f", "rune_of_phantom_archer")
        equip(game, "q", "rune_of_splitfang_arrow")
        summon_phantom_retinue(game)
        game.player.act_three.archer_phantoms[0].shots_remaining = 9
        registry = _create_registry()
        saved = encode_state(game.player, registry, lambda item: None)
        restored = decode_state(saved, registry, lambda item: None)
        self.assertEqual(restored.act_three.ability_runes, game.player.act_three.ability_runes)
        self.assertEqual(restored.act_three.archer_phantoms[0].shots_remaining, 9)
        self.assertTrue(restored.act_three.archer_phantoms[0].mirror)


class RuneMenuKeyboardChecks(unittest.TestCase):
    def choices_menu(self):
        from acts.act_three.rune_master.runtime import choose_card

        game = state()
        open_menu(game, 0)
        advance_menu(game, 1000)
        menu = game.act_three.rune_menu
        index = next(index for index, card in enumerate(menu.abilities) if card.slot == "q")
        choose_card(game, index, 1000)
        advance_menu(game, 2000)
        self.assertEqual((menu.page, menu.phase), ("choices", "idle"))
        return game

    def press(self, game, key, now, repeat=False):
        import pygame
        from acts.act_three.rune_master.input import handle_rune_menu_event

        with patch("pygame.time.get_ticks", return_value=now):
            self.assertTrue(handle_rune_menu_event(pygame.event.Event(pygame.KEYDOWN, key=key, repeat=repeat), game, None))

    def test_first_space_selects_and_second_space_confirms_the_rune(self):
        import pygame

        game = self.choices_menu()
        menu = game.act_three.rune_menu
        self.press(game, pygame.K_SPACE, 2100)
        self.assertEqual(menu.selected_choice, 0)
        self.assertIsNone(menu.pending_button_action)
        self.assertNotIn("q", game.player.act_three.ability_runes)
        self.press(game, pygame.K_SPACE, 2200)
        self.assertEqual(menu.pending_button_action, "confirm")
        self.assertNotIn("q", game.player.act_three.ability_runes)
        advance_menu(game, 2380)
        advance_menu(game, 4000)
        self.assertEqual(game.player.act_three.ability_runes["q"], menu.choices[0].id)

    def test_space_selects_new_focus_before_confirming_and_ignores_repeat(self):
        import pygame

        game = self.choices_menu()
        menu = game.act_three.rune_menu
        self.press(game, pygame.K_SPACE, 2100)
        self.press(game, pygame.K_SPACE, 2150, repeat=True)
        self.assertIsNone(menu.pending_button_action)
        self.press(game, pygame.K_RIGHT, 2200)
        self.assertEqual(menu.focus, 1)
        self.press(game, pygame.K_SPACE, 2300)
        self.assertEqual(menu.selected_choice, 1)
        self.assertIsNone(menu.pending_button_action)
        self.press(game, pygame.K_SPACE, 2400)
        self.assertEqual(menu.pending_button_action, "confirm")
        advance_menu(game, 2580)
        advance_menu(game, 4000)
        self.assertEqual(game.player.act_three.ability_runes["q"], menu.choices[1].id)


if __name__ == "__main__":
    unittest.main()
