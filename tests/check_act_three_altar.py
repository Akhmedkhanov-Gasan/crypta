from pathlib import Path
import os
import random
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from acts.act_three.abilities.paladin_runes import effective_dodge_chance
from acts.act_three.bloody_altar.catalog import PACTS, PACTS_BY_ID, eligible_pacts
from acts.act_three.abilities.catalog import SUBCLASS_DEFINITIONS
from acts.act_three.bloody_altar.effects import (
    begin_basic_attack, finish_player_action, incoming_attack_damage, outgoing_multiplier,
    pay_seal_cost, record_original_kill,
)
from acts.act_three.bloody_altar.presentation import draw_altar_menu, get_assets, get_layout, world_frames
from acts.act_three.bloody_altar.runtime import close_altar, confirm_pact, open_altar, advance_altar, choose_pact
from acts.act_three.bloody_altar.input import handle_key, handle_pointer
from acts.act_three.combat.damage import scaled_attack_damage
from acts.act_three.floor_generation import build_act_three_floor
from acts.act_three.floors import ACT_THREE_FLOORS
from acts.act_three.forge import can_forge_upgrade
from acts.act_three.npc_dialogue import get_npc_dialogue
from acts.act_three.rune_master.access import can_modify_rune
from acts.act_three.rune_master.selection import apply_rune
from acts.act_three.trader import buy_trader_item, sell_trader_item
from acts.act_three.world_geometry import reachable_cells
from acts.act_two.abilities import ability_charge_required
from application.run_session import _create_registry
from game.healing import heal_player
from game.persistence.state_codec import decode_state, encode_state
from game.progression import apply_attribute_upgrade
from game.state import EnemyState, GameState, PlayerState
from levels import FLOOR_CONFIGS
from presentation.layout import ACT_THREE_TILE_SIZE
from systems.player_combat import attack_enemy, damage_player, try_block_enemy_attack
from systems.base_abilities import request_class_ability, cast_directional_ability, cast_mage_arcane_burst
from presentation.figma_ui import figma_rect
from game.factories import create_floor_state
from acts.act_three.cartography.assets import load_map_assets
from acts.act_three.cartography.renderer import draw_full_map, draw_minimap
from acts.act_three.presentation.hud.layout import get_act_three_hud_layout
from acts.act_three.bloody_altar.presentation import draw_world_altar
from acts.act_three.bloody_altar.motion import poses, hitbox
from acts.act_three.bloody_altar.world_effects import draw_foreground_effects, draw_ground_glow


def enemy(health=1000, x=5, y=5):
    return EnemyState(type="goblin", name=f"target-{x}-{y}", column=x, row=y, health=health, max_health=health,
                      aggro_radius=5, wander_chance=0, move_every=1, attack_kind="melee", attack_range=1,
                      damage_by_mode={}, color=(0, 0, 0), sleeping_color=(0, 0, 0), retreat_jump_chance=0)


TOWER_PACTS = tuple(pact for pact in PACTS if pact.rarity is not None)


def game(subclass="archer"):
    hero = PlayerState(40, 20, 10, 10, player_class=SUBCLASS_DEFINITIONS[subclass].parent_class, subclass=subclass)
    grid = ["#########"] + ["#.......#"] * 7 + ["#########"]
    grid[4] = "#...#...#"
    floor = SimpleNamespace(map=grid, player_column=4, player_row=5, barriers=set(), presentation_act=3,
                            enemies=[], chests=[], breakable_crates=[], act_three_npcs=[], trial_safe_cells=set(),
                            visible_cells={(x, y) for x in range(9) for y in range(9)},
                            act_three_bloody_altar={"position": (4, 4), "offers": [], "claimed": False})
    return GameState(len(FLOOR_CONFIGS) - 1, floor, hero, [])


def accept(state, identifier):
    precursor = PACTS_BY_ID[identifier].precursor
    if precursor:
        state.player.act_two.bloody_pact_id = precursor
    state.floor.act_three_bloody_altar["offers"] = [identifier]
    open_altar(state, current_time=0)
    advance_altar(state, 480)
    assert choose_pact(state, 0, 480)
    assert confirm_pact(state, 480)
    assert state.player.act_three.altar_pact_id is None
    advance_altar(state, 1540)


class PactChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_catalogue_has_twelve_and_only_matching_evolutions(self):
        self.assertEqual(len(TOWER_PACTS), 12)
        state = game()
        self.assertEqual(len(eligible_pacts(state.player)), 8)
        for parent in ("open_wound", "broken_seal", "glass_heart", "blood_hunger"):
            state.player.act_two.bloody_pact_id = parent
            choices = eligible_pacts(state.player)
            self.assertEqual(len(choices), 9)
            self.assertEqual([p.precursor for p in choices if p.precursor], [parent])

    def test_offers_are_unique_weighted_persistent_and_never_two_legendaries(self):
        rare_count = 0
        for seed in range(120):
            random.seed(seed)
            state = game()
            self.assertTrue(open_altar(state))
            offers = list(state.floor.act_three_bloody_altar["offers"])
            self.assertEqual(len(set(offers)), 3)
            legendary = sum(PACTS_BY_ID[p].rarity == "legendary" for p in offers)
            self.assertLessEqual(legendary, 1)
            rare_count += legendary
            close_altar(state)
            open_altar(state)
            self.assertEqual(offers, state.floor.act_three_bloody_altar["offers"])
        self.assertGreater(rare_count, 0)
        self.assertLess(rare_count, 40)

    def test_all_tower_pacts_can_be_claimed_once_by_each_subclass(self):
        for subclass in SUBCLASS_DEFINITIONS:
            for pact in TOWER_PACTS:
                with self.subTest(subclass=subclass, pact=pact.id):
                    state = game(subclass)
                    state.player.act_two.bloody_pact_id = pact.precursor
                    self.assertIn(pact, eligible_pacts(state.player))
                    accept(state, pact.id)
                    self.assertEqual(state.player.act_three.altar_pact_id, pact.id)
                    self.assertTrue(state.floor.act_three_bloody_altar["claimed"])
                    self.assertFalse(state.act_three.altar_menu_open)
                    self.assertIsNone(state.player.act_two.bloody_pact_id)
                    open_altar(state)
                    self.assertFalse(state.act_three.altar_menu_open)

    def test_carapace_disables_both_rolls_and_reduces_only_attacks(self):
        state = game()
        accept(state, "blood_carapace")
        state.player.dodge_chance = 1
        state.player.selected_rune_id = "rune_of_impact"
        self.assertEqual(effective_dodge_chance(state.player), 0)
        self.assertFalse(try_block_enemy_attack(state, "foe"))
        self.assertEqual(damage_player(state, 10, is_attack=True), 7)
        state.player.health = 20
        self.assertEqual(damage_player(state, 10, damage_kind="magic", is_attack=True), 7)
        state.player.health = 20
        self.assertEqual(damage_player(state, 10), 10)

    def test_final_word_uses_health_before_hit(self):
        for subclass in SUBCLASS_DEFINITIONS:
            with self.subTest(subclass=subclass):
                state, foe = game(subclass), enemy(100)
                state.player.health = state.player.max_health
                accept(state, "final_word")
                foe.health = 51
                self.assertEqual(scaled_attack_damage(state.player, foe, 10, False, "hero"), 7)
                foe.health = 50
                self.assertEqual(scaled_attack_damage(state.player, foe, 10, False, "hero"), 16)

    def test_chain_applies_to_basics_resets_on_miss_and_turn_action(self):
        state, foe = game(), enemy()
        state.floor.enemies = [foe]
        accept(state, "insatiable_edge")
        for expected in (1, 2, 3, 4, 4):
            attack_enemy(state, foe, 10, 10, 0, basic_attack=True)
            self.assertEqual(state.player.act_three.altar_attack_chain, expected)
            finish_player_action(state.player)
        self.assertEqual(scaled_attack_damage(state.player, foe, 10, False, "hero"), 10)
        foe.dodge_chance = 1
        attack_enemy(state, foe, 10, 10, 0, basic_attack=True)
        self.assertEqual(state.player.act_three.altar_attack_chain, 0)
        begin_basic_attack(state.player)
        finish_player_action(state.player)
        finish_player_action(state.player)
        self.assertEqual(state.player.act_three.altar_attack_chain, 0)
        state.player.health = 10
        self.assertEqual(heal_player(state.player, 10), 6)

    def test_exposed_heart_changes_both_critical_multipliers(self):
        state, foe = game(), enemy()
        accept(state, "exposed_heart")
        self.assertEqual(scaled_attack_damage(state.player, foe, 4, True, "hero"), 11)
        with patch("acts.act_three.bloody_altar.effects.random.random", return_value=0.1):
            self.assertEqual(incoming_attack_damage(state.player, 8), 16)
        with patch("acts.act_three.bloody_altar.effects.random.random", return_value=0.9):
            self.assertEqual(incoming_attack_damage(state.player, 8), 8)

    def test_opposite_group_pacts_use_target_radius_and_ignore_allies(self):
        for identifier in ("lone_prey", "feast_of_many"):
            state, target, other = game(), enemy(x=1), enemy(x=6)
            accept(state, identifier)
            state.floor.enemies = [target, other]
            grouped = outgoing_multiplier(state.player, target, state.floor)
            self.assertEqual(grouped, 1.4 if identifier == "feast_of_many" else 0.75)
            other.possessed_by_summoner = True
            isolated = outgoing_multiplier(state.player, target, state.floor)
            self.assertEqual(isolated, 1.4 if identifier == "lone_prey" else 0.75)

    def test_reprieve_saves_recharges_only_originals_and_keeps_health_cost(self):
        state = game()
        accept(state, "deaths_reprieve")
        self.assertEqual(state.player.max_health, 28)
        neighbor = enemy()
        state.floor.enemies = [neighbor]
        self.assertEqual(damage_player(state, 100), 19)
        self.assertEqual(state.player.health, 1)
        self.assertFalse(state.player.act_three.reprieve_ready)
        self.assertEqual(heal_player(state.player, 10), 5)
        self.assertGreater(neighbor.stun_turns, 0)
        summoned = enemy()
        summoned.is_summoned = True
        record_original_kill(state, summoned)
        summoned.is_summoned = False
        summoned.altar_original_enemy = False
        record_original_kill(state, summoned)
        self.assertEqual(state.player.act_three.reprieve_kills, 0)
        for _ in range(15):
            record_original_kill(state, enemy())
        self.assertTrue(state.player.act_three.reprieve_ready)
        self.assertEqual(heal_player(state.player, 10), 10)
        apply_attribute_upgrade(state.player, "fortitude")
        self.assertEqual(state.player.max_health, 29)

    def test_black_tribute_blocks_every_service_but_keeps_equipment(self):
        state = game()
        state.player.weapon_rank = 2
        state.player.gold_count = 100
        accept(state, "black_tribute")
        self.assertFalse(buy_trader_item(state, "potion"))
        self.assertFalse(sell_trader_item(state, "monster_parts"))
        self.assertFalse(can_forge_upgrade(state.player, "weapon"))
        self.assertFalse(can_modify_rune(state.player, "f"))
        self.assertFalse(apply_rune(state, SimpleNamespace(slot="q")))
        self.assertEqual((state.player.weapon_rank, state.player.gold_count), (2, 100))
        self.assertEqual(scaled_attack_damage(state.player, enemy(), 10, False, "hero"), 24)
        for npc in ("trader", "blacksmith", "rune_master"):
            self.assertEqual(len(get_npc_dialogue(state, {"type": npc})), 1)

    def test_crimson_replaces_open_wound_and_bleeds_without_recursion(self):
        state, foe = game(), enemy()
        accept(state, "crimson_rupture")
        attack_enemy(state, foe, 10, 10, 0)
        self.assertEqual((foe.bleed_damage, foe.bleed_turns), (2, 3))
        self.assertEqual(heal_player(state.player, 10), 4)

    def test_shattered_seal_cost_is_rounded_lethal_and_not_blocked_by_armor(self):
        state = game()
        accept(state, "shattered_seal")
        self.assertEqual(ability_charge_required(state.player), 1)
        state.player.armor_rank = 5
        self.assertTrue(pay_seal_cost(state))
        self.assertEqual(state.player.health, 18)
        state.player.health = 1
        self.assertFalse(pay_seal_cost(state))
        self.assertEqual(state.player.health, 0)
        self.assertFalse(can_modify_rune(state.player, "e"))

    def test_splintered_heart_replaces_old_damage_and_health_penalties(self):
        state = game()
        state.player.max_health = 30
        state.player.act_two.bloody_pact_health_penalty = 10
        accept(state, "splintered_heart")
        self.assertEqual(state.player.max_health, 24)
        self.assertEqual(state.player.act_three.altar_health_penalty, 16)
        self.assertEqual(scaled_attack_damage(state.player, enemy(), 10, False, "hero"), 18)
        apply_attribute_upgrade(state.player, "fortitude")
        self.assertEqual(state.player.max_health, 25)

    def test_endless_hunger_heals_actual_damage_only_and_forbids_other_healing(self):
        state, foe = game(), enemy(3)
        accept(state, "endless_hunger")
        self.assertEqual(heal_player(state.player, 10), 0)
        self.assertTrue(attack_enemy(state, foe, 100, 100, 0))
        self.assertEqual(state.player.health, 21)
        self.assertAlmostEqual(state.player.act_three.altar_lifesteal_progress, 0.2)
        self.assertEqual(incoming_attack_damage(state.player, 10), 15)
        attack_enemy(state, enemy(), 10, 10, 0, attacker_name="familiar", grant_ability_charge=False)
        self.assertEqual(state.player.health, 21)

    def test_save_roundtrip_preserves_offers_pact_and_recharge(self):
        state = game()
        accept(state, "deaths_reprieve")
        damage_player(state, 100)
        state.player.act_three.reprieve_kills = 7
        registry = _create_registry()
        registry["types.SimpleNamespace"] = SimpleNamespace
        snapshot = encode_state(state, registry, lambda value: None)
        restored = decode_state(snapshot, registry, lambda value: None)
        self.assertEqual(restored.player.act_three.reprieve_kills, 7)
        self.assertFalse(restored.player.act_three.reprieve_ready)
        self.assertEqual(restored.floor.act_three_bloody_altar, state.floor.act_three_bloody_altar)
        self.assertEqual(restored.player.max_health, state.player.max_health)

    def test_all_icons_artwork_animation_and_confirmation_render(self):
        self.assertEqual(len(world_frames()), 64)
        self.assertTrue(all(frame.get_size() == (ACT_THREE_TILE_SIZE, ACT_THREE_TILE_SIZE) for frame in world_frames()))
        self.assertTrue(all(pact.id in get_assets() for pact in PACTS))
        surface = pygame.Surface((1280, 720))
        out = Path("tmp/altar_checks")
        out.mkdir(parents=True, exist_ok=True)
        for offset in range(0, 12, 3):
            state = game()
            state.floor.act_three_bloody_altar["offers"] = [p.id for p in PACTS[offset:offset + 3]]
            open_altar(state, current_time=0)
            advance_altar(state, 480)
            choose_pact(state, 0, 480)
            self.assertTrue(draw_altar_menu(surface, state, 1000))
            pygame.image.save(surface, out / f"offers_{offset // 3}.png")
        confirm_pact(state, 1000)
        advance_altar(state, 1420)
        self.assertTrue(draw_altar_menu(surface, state, 1600))
        pygame.image.save(surface, out / "confirmation.png")

    def test_console_window_renders_without_world_altar(self):
        state = game()
        state.floor.act_three_bloody_altar = None
        self.assertTrue(open_altar(state, from_console=True))
        self.assertTrue(draw_altar_menu(pygame.Surface((1280, 720)), state))
        close_altar(state)
        self.assertIsNone(state.act_three.altar_console)

    def test_code_effects_are_visible_outside_sprite_and_animate(self):
        frames = []
        for now in (0, 600):
            surface = pygame.Surface((256, 256), pygame.SRCALPHA)
            draw_ground_glow(surface, (80, 80), now, 64)
            draw_foreground_effects(surface, (80, 80), now, 64)
            bounds = surface.get_bounding_rect()
            self.assertLess(bounds.top, 80)
            self.assertGreater(bounds.width, 64)
            frames.append(pygame.image.tobytes(surface, "RGBA"))
        self.assertNotEqual(frames[0], frames[1])

    def test_float_hover_selection_and_confirmation_poses(self):
        state = game()
        state.floor.act_three_bloody_altar["offers"] = ["final_word", "lone_prey", "blood_carapace"]
        open_altar(state, current_time=0)
        menu = state.act_three.altar_motion
        self.assertEqual([pose.alpha for pose in poses(menu, get_layout(), 0)], [0, 0, 0])
        advance_altar(state, 480)
        first = poses(menu, get_layout(), 500)
        later = poses(menu, get_layout(), 900)
        self.assertNotEqual(first[0].position, later[0].position)
        self.assertTrue(choose_pact(state, 0, 1000))
        with patch("pygame.time.get_ticks", return_value=1200):
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT), state)
            self.assertEqual(menu.focus, 1)
            self.assertEqual(menu.selected_choice, 0)
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), state)
            self.assertEqual(menu.selected_choice, 1)
            self.assertIsNone(menu.pending_button_action)
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), state)
            self.assertEqual(menu.pending_button_action, "confirm")
        advance_altar(state, 1380)
        self.assertEqual(menu.phase, "confirming")
        self.assertIsNone(state.player.act_three.altar_pact_id)
        advance_altar(state, 1800)
        centered = poses(menu, get_layout(), 1800)
        self.assertEqual(len(centered), 1)
        self.assertEqual(centered[0].rect.centerx, 640)
        self.assertTrue(hitbox(get_layout(), centered[0]).collidepoint(centered[0].rect.center))
        self.assertIsNone(state.player.act_three.altar_pact_id)
        advance_altar(state, 2180)
        self.assertEqual(state.player.act_three.altar_pact_id, "lone_prey")
        count = len(state.events)
        advance_altar(state, 2200)
        self.assertEqual(len(state.events), count)
        advance_altar(state, 2440)
        self.assertFalse(state.act_three.altar_menu_open)

    def test_pointer_drag_and_focus_loss_cancel_pressed_control(self):
        state = game()
        open_altar(state, current_time=0)
        down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)
        up = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1)
        with patch("pygame.time.get_ticks", return_value=1000):
            card = figma_rect(get_layout()["pacts"]["pact_01"]["hitbox"]).center
            handle_pointer(down, state, card)
            handle_pointer(up, state, (0, 0))
            self.assertIsNone(state.act_three.altar_selected)
            handle_pointer(down, state, card)
            handle_pointer(pygame.event.Event(pygame.WINDOWFOCUSLOST), state, None)
            handle_pointer(up, state, card)
            self.assertIsNone(state.act_three.altar_selected)

    def test_animated_menu_survives_save_and_renders_at_native_scales(self):
        state = game()
        open_altar(state, current_time=0)
        advance_altar(state, 480)
        choose_pact(state, 1, 600)
        registry = _create_registry()
        registry["types.SimpleNamespace"] = SimpleNamespace
        restored = decode_state(encode_state(state, registry, lambda value: None), registry, lambda value: None)
        self.assertEqual(restored.act_three.altar_motion.selected_choice, 1)
        self.assertEqual(len(restored.act_three.altar_motion.choices), 3)
        for scale in (0.75, 1.5):
            surface = pygame.Surface((round(1280 * scale), round(720 * scale)), pygame.SRCALPHA)
            self.assertTrue(draw_altar_menu(surface, restored, 1200, (round(640 * scale), round(360 * scale)), render_scale=scale))
            self.assertGreater(surface.get_bounding_rect().width, 0)

    def test_floor_ten_generation_has_one_reachable_altar_and_rune_master(self):
        for seed in (10, 31, 77):
            random.seed(seed)
            floor = build_act_three_floor(ACT_THREE_FLOORS[2], len(FLOOR_CONFIGS) - 1, len(FLOOR_CONFIGS))
            altar = floor["act_three_bloody_altar"]
            self.assertEqual(altar["offers"], [])
            self.assertFalse(altar["claimed"])
            self.assertEqual(sum(npc["type"] == "rune_master" for npc in floor["npcs"]), 1)
            reachable = reachable_cells(floor["map"], floor["player_start"], floor["barriers"])
            x, y = altar["position"]
            self.assertTrue(any(cell in reachable for cell in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))))
            self.assertFalse(any(foe["position"] == altar["position"] for foe in floor["enemies"]))

    def test_floor_nine_still_places_trader_smith_and_subclass_trials(self):
        for index, subclass in enumerate(("assassin", "archer", "berserker", "paladin", "warlock", "summoner")):
            with self.subTest(subclass=subclass):
                random.seed(100 + index)
                config = {**ACT_THREE_FLOORS[1], "trial_subclass": subclass}
                floor = build_act_three_floor(config, len(FLOOR_CONFIGS) - 2, len(FLOOR_CONFIGS))
                self.assertIsNone(floor.get("act_three_bloody_altar"))
                self.assertEqual(sum(npc["type"] == "trader" for npc in floor["npcs"]), 1)
                self.assertEqual(sum(npc["type"] == "blacksmith" for npc in floor["npcs"]), 1)

    def test_keyboard_and_pointer_follow_rune_selection_and_release_confirmation(self):
        state = game()
        state.floor.act_three_bloody_altar["offers"] = ["final_word", "lone_prey", "blood_carapace"]
        open_altar(state, current_time=0)
        with patch("pygame.time.get_ticks", return_value=1000):
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2), state)
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), state)
            self.assertEqual(state.act_three.altar_motion.pending_button_action, "confirm")
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, repeat=True), state)
            self.assertIsNone(state.player.act_three.altar_pact_id)
            handle_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), state)
            self.assertFalse(state.act_three.altar_menu_open)
            open_altar(state, current_time=0)
            click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)
            release = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1)
            card = figma_rect(get_layout()["pacts"]["pact_03"]["hitbox"]).center
            handle_pointer(click, state, card)
            self.assertIsNone(state.act_three.altar_selected)
            handle_pointer(release, state, card)
            self.assertEqual(state.act_three.altar_selected, 2)
            confirm = figma_rect(get_layout()["confirm_button"]["hitbox"]).center
            handle_pointer(click, state, confirm)
            self.assertIsNone(state.act_three.altar_motion.pending_button_action)
            handle_pointer(release, state, confirm)
            self.assertEqual(state.act_three.altar_motion.pending_button_action, "confirm")
        advance_altar(state, 1180)
        self.assertTrue(state.act_three.altar_confirming)
        self.assertIsNone(state.player.act_three.altar_pact_id)
        advance_altar(state, 1980)
        self.assertEqual(state.player.act_three.altar_pact_id, "blood_carapace")

    def test_real_floor_factory_world_and_full_map_render_altar(self):
        random.seed(31)
        index = next(i for i, config in enumerate(FLOOR_CONFIGS) if config.get("random_bloody_altar"))
        floor = create_floor_state(index)
        self.assertIsNotNone(floor.act_three_bloody_altar)
        floor.explored_cells = {(x, y) for y, row in enumerate(floor.map) for x in range(len(row))}
        floor.visible_cells = set(floor.explored_cells)
        state = GameState(index, floor, game().player, [])
        layout = get_act_three_hud_layout()
        assets = {"act_three_hud_layout": layout, "act_three_map_images": load_map_assets(layout)}
        surface = pygame.Surface((1280, 720), pygame.SRCALPHA)
        draw_minimap(surface, state, assets, 1000)
        state.act_three.map_open = True
        state.act_three.map_opened_at = 0
        draw_full_map(surface, state, assets, 1000)
        pygame.image.save(surface, "tmp/altar_checks/full_map.png")
        x, y = floor.act_three_bloody_altar["position"]
        context = SimpleNamespace(floor=floor, view_surface=pygame.Surface((216, 216), pygame.SRCALPHA),
                                  camera_x=x * 72 - 72, camera_y=y * 72 - 72)
        draw_world_altar(context, 1000)
        self.assertGreater(context.view_surface.get_bounding_rect().width, 0)
        preview = pygame.Surface(context.view_surface.get_size())
        preview.fill((20, 18, 23))
        preview.blit(context.view_surface, (0, 0))
        pygame.image.save(pygame.transform.scale(preview, (648, 648)), "tmp/altar_checks/world_effects.png")
        floor.act_three_bloody_altar["claimed"] = True
        draw_world_altar(context, 1090)

    def test_old_player_save_receives_pact_defaults(self):
        hero = game().player
        del hero.act_three.altar_pact_id
        del hero.act_three.reprieve_ready
        del hero.act_three.reprieve_kills
        registry = _create_registry()
        restored = decode_state(encode_state(hero, registry, lambda value: None), registry, lambda value: None)
        self.assertIsNone(restored.act_three.altar_pact_id)
        self.assertFalse(restored.act_three.reprieve_ready)
        self.assertEqual(restored.act_three.reprieve_kills, 0)

    def test_shattered_seal_actual_casts_pay_once_for_each_base_class(self):
        for player_class, subclass in (("rogue", "archer"), ("warrior", "paladin"), ("mage", "warlock")):
            with self.subTest(player_class=player_class):
                state = game()
                state.player.player_class = player_class
                state.player.subclass = subclass
                if player_class == "warrior":
                    state.player.act_two.class_upgrade_ranks["warrior_rhythm"] = 2
                accept(state, "shattered_seal")
                state.player.ability_kill_charge = 1
                request_class_ability(state)
                if player_class == "warrior":
                    self.assertTrue(cast_directional_ability(state, 1, 0, lambda *args: None))
                elif player_class == "mage":
                    self.assertTrue(cast_mage_arcane_burst(state, (5, 5), lambda *args: None))
                from acts.act_three.abilities.blood_magic import skill_health_cost

                expected_health = 18 - (skill_health_cost(state.player, "e") if player_class == "mage" else 0)
                self.assertEqual(state.player.health, expected_health)
                self.assertEqual(state.player.ability_kill_charge, 0)


if __name__ == "__main__":
    unittest.main()
