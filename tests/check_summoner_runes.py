from math import ceil
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from acts.act_three.abilities.summoner import (
    confirm_summoner_familiar_summon, damage_summoner_familiar, release_summoner_familiar,
    request_greater_manifestation, resolve_summoner_familiar_turn, select_summoner_familiar_summon_target,
    summoner_familiar_summon_targets,
)
from acts.act_three.abilities.manifestation_targeting import manifestation_targets, select_manifestation_target
from acts.act_three.abilities.summoner_lifecycle import maintain_summoner, restore_summoner_state
from acts.act_three.abilities.summoner_runes import familiar_is_away, familiar_recharge_requirement
from acts.act_three.ability_scaling import familiar_damage_range, magical_attack_damage_range, summoner_attack_multiplier
from acts.act_three.combat.attacks import perform_summoner_attack
from acts.act_three.presentation.summoner.familiar import summoner_familiar_sprite
from acts.act_three.presentation.summoner.rune_effects import draw_summoner_rune_effects, draw_totem_aura, draw_possession_mark
from acts.act_three.rune_master.catalog import upgrade_choices
from acts.act_three.rune_master.definitions import ABSORPTION_ATTACKS, ABSORPTION_DAMAGE_MULTIPLIER
from acts.act_three.rune_master.selection import apply_rune
from acts.act_three.settings import SUMMONER_TRUE_FORM_CHARGES, SUMMONER_TRUE_FORM_DAMAGE_BONUS
from application.run_session import _create_registry
from game.persistence.state_codec import decode_state, encode_state
from game.state import FloorState
from systems.base_abilities import cast_mage_arcane_burst
from systems.player_combat import attack_enemy, try_block_enemy_attack
from tests.check_act_three_runes import enemy, equip, state


def summoner(enemies=()):
    game = state("summoner", enemies)
    game.player.player_class = "mage"
    old = game.floor
    game.floor = FloorState(map=old.map, player_column=old.player_column, player_row=old.player_row,
                            enemies=old.enemies, chests=[], potions=[], stairs_column=1, stairs_row=1,
                            boss_door=None, boss_room=None, boss_columns=[], boss_emitters=[],
                            seal_boss_door_during_fight=False, boss_fight_started=False, presentation_act=3,
                            visible_cells=old.visible_cells)
    game.visited_floors[game.floor_index] = game.floor
    return game


class SummonerRuneChecks(unittest.TestCase):
    def setUp(self):
        for name in ("drop_from_monster", "try_spawn_enemy_after_death", "release_mimic_loot"):
            mocked = patch(f"systems.player_combat.{name}")
            mocked.start()
            self.addCleanup(mocked.stop)
        roll = patch("systems.player_combat.roll_player_damage", side_effect=lambda low, high: low)
        roll.start()
        self.addCleanup(roll.stop)

    def summon(self, game, position=(6, 5), rune=None):
        if rune:
            equip(game, "q", rune)
        self.assertTrue(release_summoner_familiar(game))
        self.assertTrue(select_summoner_familiar_summon_target(game, position))
        self.assertTrue(confirm_summoner_familiar_summon(game, 100))

    def ultimate(self, game, rune=None):
        if rune:
            equip(game, "f", rune)
        self.assertTrue(request_greater_manifestation(game, 1000))

    def manifest(self, game, position=(6, 5), rune=None):
        if rune:
            equip(game, "f", rune)
        self.assertFalse(request_greater_manifestation(game, 1000))
        self.assertTrue(select_manifestation_target(game, position))
        self.assertTrue(request_greater_manifestation(game, 1100))
        return game.player.act_three.summoner_manifestation

    def familiar_turn(self, game):
        game.player.familiar_turn_started_at += 200
        resolve_summoner_familiar_turn(game)

    def test_all_four_runes_and_icons_are_connected(self):
        for slot in ("q", "f"):
            game = summoner()
            cards = upgrade_choices(game.player, slot)
            self.assertEqual(len(cards), 2)
            for card in cards:
                self.assertFalse(card.placeholder)
                self.assertTrue(apply_rune(game, card))
                self.assertTrue(all(Path(path).is_file() for path in card.icon_paths[:2]))

    def test_manifestation_preview_and_escape_keep_familiar_and_charge(self):
        from acts.act_three.input.keyboard import handle_act_three_key_event

        game = summoner()
        self.summon(game, (6, 5), "rune_of_spirit_totem")
        player = game.player
        player.debug_unlimited_abilities = False
        player.unlocked_ability_slots.add("f")
        self.assertFalse(request_greater_manifestation(game, 1000))
        self.assertFalse(player.act_three.summoner_manifestation_aiming)
        player.summoner_true_form_charge = SUMMONER_TRUE_FORM_CHARGES
        self.assertFalse(request_greater_manifestation(game, 1000))
        self.assertTrue(player.act_three.summoner_manifestation_aiming)
        self.assertNotIn((6, 5), manifestation_targets(game))
        self.assertIsNone(player.act_three.summoner_manifestation)

        keyboard = "acts.act_three.input.keyboard"
        with patch(f"{keyboard}.set_summoner_staff_cursor"), patch(f"{keyboard}._commit_summoner_turn") as commit:
            repeat = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f, repeat=True)
            self.assertTrue(handle_act_three_key_event(repeat, game))
            self.assertTrue(player.act_three.summoner_manifestation_aiming)
            escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
            self.assertTrue(handle_act_three_key_event(escape, game))
            commit.assert_not_called()
        self.assertFalse(player.act_three.summoner_manifestation_aiming)
        self.assertIsNone(player.act_three.summoner_manifestation)
        self.assertEqual(player.summoner_true_form_charge, SUMMONER_TRUE_FORM_CHARGES)
        self.assertEqual(player.summoner_familiar_position, (6, 5))

    def test_manifestation_and_totem_coexist_and_dismissal_leaves_totem_intact(self):
        game = summoner()
        self.summon(game, (5, 6), "rune_of_spirit_totem")
        player = game.player
        spirit = self.manifest(game)
        self.assertEqual(spirit["position"], (6, 5))
        self.assertEqual(spirit["health"], spirit["max_health"])
        self.assertEqual(player.summoner_familiar_position, (5, 6))
        for now in (2100, 3100, 4100):
            player.familiar_turn_started_at = now
            resolve_summoner_familiar_turn(game)
        self.assertEqual(spirit["health"], spirit["max_health"])
        self.assertTrue(request_greater_manifestation(game, 4200))
        self.assertEqual(spirit["health"], 0)
        self.assertTrue(player.summoner_familiar_active)
        self.assertEqual(player.summoner_familiar_position, (5, 6))
        self.assertEqual(player.act_three.summoner_loss_turns, 0)

    def test_manifestation_can_land_its_last_attack_without_harming_the_familiar(self):
        foe = enemy("target", 7, 5)
        game = summoner([foe])
        self.summon(game, (5, 6), "rune_of_spirit_totem")
        spirit = self.manifest(game)
        spirit["health"] = 1
        spirit["skip_turn"] = False
        game.player.summoner_familiar_skip_turn = True
        game.player.familiar_turn_started_at = 2100
        resolve_summoner_familiar_turn(game)
        base_damage, _ = magical_attack_damage_range(game.player)
        self.assertEqual(100 - foe.health, base_damage + SUMMONER_TRUE_FORM_DAMAGE_BONUS)
        self.assertEqual(spirit["health"], 0)
        self.assertEqual(game.player.health, 40)
        self.assertTrue(game.player.summoner_familiar_active)

    def test_soul_devourer_pays_increasing_hp_cost_and_keeps_its_soul_after_save(self):
        first, second = enemy("first", 7, 5, 3), enemy("second", 7, 6, 1000)
        game = summoner([first, second])
        spirit = self.manifest(game, rune="rune_of_soul_devourer")
        spirit.update(health=6, skip_turn=False)
        game.player.familiar_turn_started_at = 2100
        resolve_summoner_familiar_turn(game)
        self.assertEqual(first.health, 0)
        self.assertEqual((spirit["souls"], spirit["attacks"]), (1, 1))
        self.assertGreater(spirit["health"], 6)

        registry = _create_registry()
        restored = decode_state(encode_state(game, registry, lambda item: None), registry, lambda item: None)
        restore_summoner_state(restored)
        restored_spirit = restored.player.act_three.summoner_manifestation
        self.assertEqual(restored_spirit, spirit)
        restored.player.familiar_turn_started_at = 3100
        resolve_summoner_familiar_turn(restored)
        base_damage, _ = magical_attack_damage_range(restored.player)
        self.assertEqual(1000 - restored.floor.enemies[1].health, ceil((base_damage + SUMMONER_TRUE_FORM_DAMAGE_BONUS) * 1.25))
        self.assertEqual(restored_spirit["health"], spirit["health"] - 2)

    def test_soul_devourer_cannot_heal_through_a_lethal_attack_cost(self):
        foe = enemy("target", 7, 5, 3)
        game = summoner([foe])
        spirit = self.manifest(game, rune="rune_of_soul_devourer")
        spirit.update(health=1, skip_turn=False)
        game.player.familiar_turn_started_at = 2100
        resolve_summoner_familiar_turn(game)
        self.assertEqual(foe.health, 0)
        self.assertEqual(spirit["health"], 0)

    def test_totem_assets_are_transparent_and_exactly_64_square(self):
        for name in ("idle", "attack", "destroyed"):
            image = pygame.image.load(f"assets/sprites/act_3/player/summoner/totem/totem_{name}.png")
            self.assertEqual(image.get_size(), (64, 64))
            self.assertEqual(image.get_at((0, 0)).a, 0)
            bounds = image.get_bounding_rect(min_alpha=8)
            self.assertGreater(bounds.left, 0)
            self.assertLess(bounds.right, 64)
            self.assertEqual(bounds.bottom, 60)

    def test_totem_can_only_be_placed_on_adjacent_cells(self):
        game = summoner()
        equip(game, "q", "rune_of_spirit_totem")
        self.assertNotIn((8, 5), summoner_familiar_summon_targets(game))
        self.assertTrue(all(max(abs(x - 5), abs(y - 5)) == 1 for x, y in summoner_familiar_summon_targets(game)))
        self.summon(game, (6, 5))
        self.assertEqual(game.player.summoner_familiar_position, (6, 5))
        self.assertEqual(game.player.act_three.summoner_familiar_mode, "totem")

    def test_totem_attacks_within_three_cells_without_moving(self):
        foe = enemy("target", 9, 5)
        game = summoner([foe])
        self.summon(game, (6, 5), "rune_of_spirit_totem")
        self.familiar_turn(game)
        self.familiar_turn(game)
        damage, _ = familiar_damage_range(game.player)
        self.assertEqual(100 - foe.health, damage)
        self.assertEqual(game.player.summoner_familiar_position, (6, 5))

    def test_totem_ignores_distant_targets(self):
        foe = enemy("target", 9, 6)
        foe.is_aggro = True
        game = summoner([foe])
        self.summon(game, (5, 6), "rune_of_spirit_totem")
        for _ in range(4):
            self.familiar_turn(game)
        self.assertEqual(foe.health, 100)
        self.assertEqual(game.player.summoner_familiar_position, (5, 6))

    def test_possession_targets_enemies_but_not_bosses(self):
        normal, boss = enemy("normal", 6, 5), enemy("boss", 7, 5)
        boss.type = "lantern_warden"
        game = summoner([normal, boss])
        equip(game, "q", "rune_of_possession")
        self.assertIn((6, 5), summoner_familiar_summon_targets(game))
        self.assertNotIn((7, 5), summoner_familiar_summon_targets(game))

    def test_possessed_host_attacks_using_its_own_damage(self):
        host, victim = enemy("host", 7, 5), enemy("victim", 8, 5)
        host.damage_by_mode = {"melee": ((3,), (1,))}
        game = summoner([host, victim])
        self.summon(game, (7, 5), "rune_of_possession")
        self.familiar_turn(game)
        self.familiar_turn(game)
        self.assertEqual(victim.health, 97)
        self.assertTrue(host.possessed_by_summoner)
        self.assertFalse(perform_summoner_attack(game, (7, 5), lambda *args: None))

    def test_possessed_host_does_not_run_hostile_ai(self):
        from systems.enemy_turn import resolve_enemy_turn

        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        resolve_enemy_turn(game, (5, 5), False, selected_enemy_id=id(host), run_prelude=False, run_postlude=False)
        self.assertEqual(game.player.health, 40)

    def test_possession_lasts_while_the_host_is_alive_including_elites(self):
        for elite in (False, True):
            host = enemy("host", 6, 5)
            host.is_elite = elite
            game = summoner([host])
            self.summon(game, (6, 5), "rune_of_possession")
            for _ in range(30):
                self.familiar_turn(game)
            self.assertTrue(host.possessed_by_summoner)
            self.assertTrue(game.player.summoner_familiar_active)

    def test_host_death_applies_normal_loss_penalty(self):
        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        damage_summoner_familiar(game, 100)
        self.assertEqual(host.health, 0)
        self.assertFalse(host.possessed_by_summoner)
        self.assertFalse(game.player.summoner_familiar_active)
        self.assertEqual(game.player.act_three.summoner_loss_turns, 6)

    def test_absorption_empowers_attacks_without_removing_the_familiar(self):
        foe = enemy("target", 6, 5, 1000)
        game = summoner([foe])
        self.summon(game, (5, 6))
        self.ultimate(game, "rune_of_absorption")
        self.assertTrue(game.player.summoner_familiar_active)
        self.assertEqual(game.player.summoner_familiar_position, (5, 6))
        self.assertIsNone(game.player.act_three.summoner_manifestation)
        base_damage, _ = magical_attack_damage_range(game.player)
        empowered_damage = ceil(base_damage * summoner_attack_multiplier(game.player) * ABSORPTION_DAMAGE_MULTIPLIER)
        for remaining in reversed(range(ABSORPTION_ATTACKS)):
            self.assertTrue(perform_summoner_attack(game, (6, 5), lambda *args: None))
            self.assertEqual(game.player.act_three.summoner_absorption_attacks, remaining)
            self.assertEqual(game.player.summoner_true_form_charge, 0)
        self.assertEqual(1000 - foe.health, ABSORPTION_ATTACKS * empowered_damage)
        self.assertTrue(game.player.summoner_familiar_active)
        self.assertTrue(perform_summoner_attack(game, (6, 5), lambda *args: None))
        self.assertEqual(game.player.summoner_true_form_charge, 1)

    def test_absorption_area_cast_consumes_one_attack_for_all_targets(self):
        foes = [enemy("first", 6, 5), enemy("second", 7, 5)]
        game = summoner(foes)
        self.summon(game, (5, 6))
        self.ultimate(game, "rune_of_absorption")
        game.player.directional_ability_aiming = True
        self.assertTrue(cast_mage_arcane_burst(game, (6, 5), lambda *args: None,
                                             effect_state=game.player.act_three.mage_arcane_burst,
                                             target_validator=lambda *args: True))
        self.assertEqual(game.player.act_three.summoner_absorption_attacks, 5)
        self.assertTrue(all(foe.health < 100 for foe in foes))

    def test_absorption_extends_range_and_adds_block(self):
        foe = enemy("target", 8, 5)
        game = summoner([foe])
        self.summon(game, (5, 6))
        self.ultimate(game, "rune_of_absorption")
        self.assertTrue(perform_summoner_attack(game, (8, 5), lambda *args: None))
        with patch("systems.player_combat.random.random", return_value=0.1):
            self.assertTrue(try_block_enemy_attack(game, "attacker"))

    def test_loss_penalty_counts_turns_and_blocks_early_summoning(self):
        foe = enemy("target", 6, 5, 1000)
        game = summoner([foe])
        self.summon(game, (5, 6))
        damage_summoner_familiar(game, 100)
        game.player.debug_unlimited_abilities = False
        game.player.unlocked_ability_slots.add("q")
        for _ in range(6):
            attack_enemy(game, foe, 4, 4, 0)
        self.assertEqual(game.player.act_three.summoner_loss_turns, 6)
        self.assertFalse(release_summoner_familiar(game))
        for _ in range(5):
            self.familiar_turn(game)
        self.assertEqual(game.player.act_three.summoner_loss_turns, 1)
        self.assertFalse(release_summoner_familiar(game))
        self.familiar_turn(game)
        self.assertEqual(game.player.act_three.summoner_loss_turns, 0)
        self.assertTrue(release_summoner_familiar(game))
        self.assertTrue(game.player.summoner_familiar_summon_aiming)

    def test_familiar_state_and_possession_survive_full_save(self):
        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        registry = _create_registry()
        restored = decode_state(encode_state(game, registry, lambda item: None), registry, lambda item: None)
        restore_summoner_state(restored)
        self.assertEqual(restored.player.act_three.summoner_possession_host, "host")
        self.assertTrue(restored.floor.enemies[0].possessed_by_summoner)

    def test_floor_transition_recalls_totem_without_loss_penalty(self):
        game = summoner()
        self.summon(game, (6, 5), "rune_of_spirit_totem")
        game.floor_index = 1
        maintain_summoner(game)
        self.assertFalse(game.player.summoner_familiar_active)
        self.assertEqual(familiar_recharge_requirement(game.player), 3)

    def test_loading_legacy_true_form_restores_familiar_and_updates_rune(self):
        game = summoner()
        self.summon(game)
        game.player.summoner_true_form_active = True
        game.player.summoner_true_form_base_max_health = 20
        game.player.summoner_familiar_max_health = game.player.summoner_familiar_health = 28
        equip(game, "f", "rune_of_cataclysm")
        registry = _create_registry()
        restored = decode_state(encode_state(game, registry, lambda item: None), registry, lambda item: None)
        restore_summoner_state(restored)
        self.assertFalse(restored.player.summoner_true_form_active)
        self.assertTrue(restored.player.summoner_familiar_active)
        self.assertEqual((restored.player.summoner_familiar_max_health, restored.player.summoner_familiar_health), (20, 20))
        self.assertEqual(restored.player.act_three.ability_runes["f"], "rune_of_soul_devourer")

    def test_totem_sprite_selects_all_three_generated_states(self):
        game = summoner()
        game.player.act_three.summoner_familiar_mode = "totem"
        game.player.summoner_familiar_health = 5
        assets = {f"summoner_totem_{name}": pygame.image.load(f"assets/sprites/act_3/player/summoner/totem/totem_{name}.png")
                  for name in ("idle", "attack", "destroyed")}
        self.assertIs(summoner_familiar_sprite(assets, game.player, 500, "left"), assets["summoner_totem_idle"])
        game.player.summoner_familiar_attack_started_at = 400
        self.assertIs(summoner_familiar_sprite(assets, game.player, 500, "left"), assets["summoner_totem_attack"])
        game.player.summoner_familiar_health = 0
        self.assertIs(summoner_familiar_sprite(assets, game.player, 500, "left"), assets["summoner_totem_destroyed"])

    def test_rune_effects_render_without_preview_files(self):
        surface = pygame.Surface((1024, 768), pygame.SRCALPHA)
        game = summoner()
        game.player.act_three.summoner_absorption_attacks = 6
        game.player.act_three.summoner_absorption_origin = (5, 5)
        game.player.act_three.summoner_rune_started_at = 100
        for now in (160, 350, 700):
            surface.fill((0, 0, 0, 0))
            draw_summoner_rune_effects(surface, game, (360, 360), 0, 0, now)
            draw_totem_aura(surface, (360, 360), game.player, now)
            draw_possession_mark(surface, (500, 360), 1, now, 6)
            self.assertGreater(surface.get_bounding_rect().width, 0)

    def test_manually_released_host_cannot_take_a_second_action(self):
        from acts.act_three.abilities.summoner_possession import release_host

        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        release_host(game)
        self.assertFalse(host.possessed_by_summoner)
        self.assertGreaterEqual(host.stun_turns, 1)

    def test_player_death_releases_host_and_clears_absorption(self):
        from acts.act_three.presentation.combat_effects import record_player_death_feedback

        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        game.player.act_three.summoner_absorption_attacks = 3
        game.player.health = 0
        record_player_death_feedback(game, 2000)
        self.assertFalse(host.possessed_by_summoner)
        self.assertIsNone(game.player.act_three.summoner_possession_host)
        self.assertFalse(familiar_is_away(game.player))

    def test_mouse_direction_and_keyboard_choose_one_adjacent_cell(self):
        from acts.act_three.abilities.summoner import select_summoner_familiar_summon_direction

        for rune in (None, "rune_of_spirit_totem"):
            game = summoner()
            game.player.facing_direction = (1, 0)
            if rune:
                equip(game, "q", rune)
            release_summoner_familiar(game)
            self.assertEqual(game.player.summoner_familiar_summon_target, (6, 5))
            self.assertTrue(select_summoner_familiar_summon_target(game, (9, 8)))
            self.assertEqual(game.player.summoner_familiar_summon_target, (6, 6))
            self.assertTrue(select_summoner_familiar_summon_direction(game, (-1, 0)))
            self.assertEqual(game.player.summoner_familiar_summon_target, (4, 5))

    def test_only_selected_summoning_cell_is_drawn(self):
        from acts.act_three.presentation.summoner.summon_effect import draw_summoner_familiar_summon_targeting
        from presentation.layout import ACT_THREE_TILE_SIZE

        game = summoner()
        game.player.facing_direction = (1, 0)
        release_summoner_familiar(game)
        surface = pygame.Surface((800, 800), pygame.SRCALPHA)
        draw_summoner_familiar_summon_targeting(surface, game, 0, 0, 1000)
        bounds = surface.get_bounding_rect()
        size = ACT_THREE_TILE_SIZE
        self.assertTrue(pygame.Rect(6 * size, 5 * size, size, size).contains(bounds))
        self.assertGreater(bounds.width, 0)

    def test_blocked_direction_keeps_a_marker_but_cannot_summon(self):
        from acts.act_three.abilities.summoner import select_summoner_familiar_summon_direction

        game = summoner()
        game.floor.map[5] = "#.....#...#"
        game.player.facing_direction = (1, 0)
        release_summoner_familiar(game)
        self.assertEqual(game.player.summoner_familiar_summon_target, (6, 5))
        self.assertFalse(confirm_summoner_familiar_summon(game, 100))
        self.assertTrue(select_summoner_familiar_summon_direction(game, (0, 1)))
        self.assertTrue(confirm_summoner_familiar_summon(game, 100))

    def test_binding_totem_transforms_existing_familiar_without_healing_it(self):
        game = summoner()
        self.summon(game)
        damage_summoner_familiar(game, 7)
        card = next(card for card in upgrade_choices(game.player, "q") if card.id == "rune_of_spirit_totem")
        self.assertTrue(apply_rune(game, card, 500))
        self.assertEqual(game.player.act_three.summoner_familiar_mode, "totem")
        self.assertEqual(game.player.summoner_familiar_health, 13)
        self.assertEqual(game.player.summoner_familiar_summoned_at, 500)
        self.assertEqual(game.player.act_three.summoner_totem_anchor, (6, 5))

    def test_totem_blocks_actual_player_movement(self):
        from systems.player_actions import try_move_player

        game = summoner()
        self.summon(game, (6, 5), "rune_of_spirit_totem")
        self.assertFalse(try_move_player(game, 6, 5, 10, 1000))
        self.assertEqual((game.floor.player_column, game.floor.player_row), (5, 5))

    def test_recalled_totem_leaves_a_visible_dissolve_effect(self):
        from acts.act_three.presentation.summoner.binding_effects import draw_familiar_recall

        game = summoner()
        self.summon(game, (6, 5), "rune_of_spirit_totem")
        with patch("pygame.time.get_ticks", return_value=1000):
            self.assertTrue(release_summoner_familiar(game))
        self.assertFalse(game.player.summoner_familiar_active)
        self.assertEqual(game.player.act_three.summoner_recall_position, (6, 5))
        surface = pygame.Surface((800, 800), pygame.SRCALPHA)
        assets = {"summoner_totem_idle": pygame.image.load("assets/sprites/act_3/player/summoner/totem/totem_idle.png")}
        draw_familiar_recall(surface, game, (320, 320), assets, 0, 0, 1150)
        self.assertGreater(surface.get_bounding_rect().width, 0)

    def test_loss_status_shows_exact_remaining_turns_and_survives_save(self):
        from acts.act_three.presentation.hud.status_effects import _active_statuses

        game = summoner()
        self.summon(game)
        damage_summoner_familiar(game, 100)
        self.familiar_turn(game)
        status = next(status for status in _active_statuses(game.player) if status.key == "familiar_loss")
        self.assertEqual((status.count, status.unit), (5, "turns"))
        registry = _create_registry()
        restored = decode_state(encode_state(game, registry, lambda item: None), registry, lambda item: None)
        restore_summoner_state(restored)
        self.assertEqual(restored.player.act_three.summoner_loss_turns, 5)

    def test_old_charge_penalty_migrates_to_turns(self):
        game = summoner()
        game.player.act_three.summoner_recall_requirement = 12
        game.player.summoner_familiar_charge = 4
        restore_summoner_state(game)
        self.assertEqual(game.player.act_three.summoner_loss_turns, 8)
        self.assertEqual(game.player.act_three.summoner_recall_requirement, 0)

    def test_possessed_pet_keeps_its_body_and_health_across_floors(self):
        from copy import deepcopy

        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        old_floor = game.floor
        new_floor = deepcopy(old_floor)
        new_floor.enemies = []
        new_floor.player_column = new_floor.player_row = 2
        game.floor = new_floor
        game.floor_index = 1
        game.visited_floors[1] = new_floor
        maintain_summoner(game)
        self.assertNotIn(host, old_floor.enemies)
        self.assertIn(host, new_floor.enemies)
        self.assertTrue(host.possessed_by_summoner)
        self.assertEqual(host.health, 100)
        self.assertNotEqual((host.column, host.row), (2, 2))

    def test_possessed_pet_does_not_chase_distant_enemies(self):
        host, foe = enemy("host", 3, 5), enemy("distant", 9, 5, 1000)
        foe.is_aggro = True
        game = summoner([host, foe])
        game.floor.player_column = 2
        self.summon(game, (3, 5), "rune_of_possession")
        for _ in range(20):
            self.familiar_turn(game)
        self.assertEqual(max(abs(host.column - 2), abs(host.row - 5)), 2)
        self.assertEqual(foe.health, 1000)

    def test_possessed_pet_returns_to_player_before_attacking(self):
        host, foe = enemy("host", 6, 5), enemy("temptation", 7, 5, 1000)
        game = summoner([host, foe])
        self.summon(game, (6, 5), "rune_of_possession")
        game.floor.player_column = 1
        game.player.summoner_familiar_skip_turn = False
        self.familiar_turn(game)
        self.assertLess(host.column, 6)
        self.assertEqual(foe.health, 1000)

    def test_possessed_pet_cannot_leave_guard_range_to_chase(self):
        host, foe = enemy("host", 6, 5), enemy("target", 8, 5, 1000)
        game = summoner([host, foe])
        self.summon(game, (6, 5), "rune_of_possession")
        for _ in range(15):
            self.familiar_turn(game)
            self.assertLessEqual(max(abs(host.column - 5), abs(host.row - 5)), 3)
        self.assertLess(foe.health, 1000)

    def test_player_can_walk_through_pet_in_corridor_and_dead_end(self):
        from acts.act_three.player_actions import resolve_act_three_player_action
        from systems.player_navigation import find_player_path

        for dead_end in (False, True):
            host = enemy("host", 6, 5)
            game = summoner([host])
            self.summon(game, (6, 5), "rune_of_possession")
            game.floor.map = ["###########"] * 11
            game.floor.map[5] = "#......####" if dead_end else "#.........#"
            self.assertEqual(find_player_path(game.floor, (6, 5)), [(6, 5)])
            event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT)
            result = resolve_act_three_player_action(game, event, (1, 0), None, False, False, 20, lambda *args: None)
            self.assertTrue(result.player_acted)
            self.assertEqual((game.floor.player_column, game.floor.player_row), (6, 5))
            self.assertEqual((host.column, host.row), (5, 5) if dead_end else (7, 5))
            self.assertTrue(game.player.summoner_familiar_skip_turn)

    def test_pet_attacks_adjacent_enemy_instead_of_chasing_aggro_target(self):
        host, close, far = enemy("host", 7, 5), enemy("close", 7, 6), enemy("far", 8, 3)
        host.damage_by_mode = {"melee": ((3,), (1,))}
        far.is_aggro = True
        game = summoner([host, close, far])
        self.summon(game, (7, 5), "rune_of_possession")
        self.familiar_turn(game)
        self.familiar_turn(game)
        self.assertEqual((host.column, host.row), (7, 5))
        self.assertEqual(close.health, 97)
        self.assertEqual(far.health, 100)

    def test_possessed_pet_keeps_two_cells_of_space_and_stops_following_at_two(self):
        from acts.act_three.abilities.summoner_companion import companion_distance

        host = enemy("host", 6, 5)
        game = summoner([host])
        self.summon(game, (6, 5), "rune_of_possession")
        self.familiar_turn(game)
        self.familiar_turn(game)
        self.assertEqual(companion_distance(host, (5, 5)), 2)
        game.floor.player_column = 3
        for _ in range(8):
            self.familiar_turn(game)
        self.assertEqual(companion_distance(host, (3, 5)), 2)
        position = host.column, host.row
        for _ in range(5):
            self.familiar_turn(game)
        self.assertEqual((host.column, host.row), position)


if __name__ == "__main__":
    unittest.main()
