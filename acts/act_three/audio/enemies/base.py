from array import array
from collections import deque
from dataclasses import dataclass
import math
import random

import pygame
import resource_store as resources

from game.events import GameEventType
from game.state import EnemyBehaviorState


def _headroom(sound):
    mixer = pygame.mixer.get_init()
    if mixer is None or mixer[1] != -16:
        return 0.75
    samples = array("h", sound.get_raw())
    if not samples:
        return 1.0
    peak = max(abs(min(samples)), abs(max(samples))) / 32768
    sampled = samples[::max(1, len(samples) // 8192)]
    rms = math.sqrt(sum(value * value for value in sampled) / len(sampled)) / 32768
    return min(1.0, 0.82 / max(peak, 0.001), 0.18 / max(rms, 0.001))


@dataclass
class _Voice:
    channel: object
    sound: object
    kind: str
    enemy: object

    def active(self):
        return pygame.mixer.get_init() is not None and self.channel.get_busy() and self.channel.get_sound() is self.sound


class EnemySoundBank:
    enemy_type = ""
    directory = None
    sound_directories = {}
    sound_patterns = {}
    profiles = {}
    attack_delay_ms = 0
    attack_kinds = ("attack",)
    distance_rolloff = 0.13
    voice_groups = {}
    max_voices = 2
    per_enemy_cooldowns = False
    replace_equal_priority = False
    retry_pending = False
    enemy_types = ()
    prepare_states = (EnemyBehaviorState.PREPARING_ATTACK,)

    def matches_enemy(self, enemy):
        return enemy.type in (self.enemy_types or (self.enemy_type,))

    def extra_sound_kind(self, event):
        return None

    def movement_sound_kind(self, event):
        return None

    def __init__(self, sounds):
        self.sounds = sounds
        self.master_volume = 1.0
        self._floor = None
        self._player = None
        self._voices = []
        self._pending = []
        self._bags = {}
        self._last = {}
        self._cooldowns = {}
        self._alerted = set()
        self._seen = deque(maxlen=128)
        self._paused = False

    @classmethod
    def load(cls):
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
            if pygame.mixer.get_num_channels() < 16:
                pygame.mixer.set_num_channels(16)
        except pygame.error:
            return cls({})
        sounds = {}
        for kind in cls.profiles:
            variants = []
            directory = cls.sound_directories.get(kind, cls.directory / kind)
            for path in resources.glob_resources(directory, cls.sound_patterns.get(kind, "*.mp3")):
                try:
                    sound = resources.load_sound(str(path))
                    variants.append((sound, _headroom(sound)))
                except (OSError, pygame.error):
                    continue
            if variants:
                sounds[kind] = variants
        return cls(sounds)

    def stop(self):
        for voice in self._voices:
            if voice.active():
                voice.channel.fadeout(100)
        self._voices.clear()
        self._pending.clear()

    def pause(self, paused):
        self._paused = paused
        for voice in self._voices:
            if voice.active():
                if paused:
                    voice.channel.pause()
                else:
                    voice.channel.unpause()

    def set_master_volume(self, volume):
        self.master_volume = max(0.0, min(1.0, volume))
        if self._floor is not None:
            for voice in self._voices:
                if voice.active():
                    self._set_volume(voice)

    def _set_volume(self, voice):
        floor = self._floor
        dx = voice.enemy.column - floor.player_column
        dy = voice.enemy.row - floor.player_row
        distance = math.hypot(dx, dy)
        gain = self.master_volume / (1 + distance * self.distance_rolloff)
        pan = max(-0.65, min(0.65, dx / 7))
        voice.channel.set_volume(gain * math.sqrt(1 - pan), gain * math.sqrt(1 + pan))

    def _play(self, kind, enemy, now):
        variants = self.sounds.get(kind)
        if not variants or self._paused or self.master_volume <= 0 or pygame.mixer.get_init() is None:
            return False
        if (enemy.column, enemy.row) not in self._floor.visible_cells:
            return False
        if kind == "prepare" and (
            enemy.behavior_state not in self.prepare_states
            or enemy.stun_turns > 0
            or enemy.possessed_by_summoner
        ):
            return False
        volume, cooldown, priority = self.profiles[kind]
        cooldown_key = (id(enemy), kind) if self.per_enemy_cooldowns else kind
        if now - self._cooldowns.get(cooldown_key, -10000) < cooldown:
            return False
        self._voices = [voice for voice in self._voices if voice.active()]
        group = self.voice_groups.get(kind, "default")
        same_enemy = next(
            (voice for voice in self._voices
             if voice.enemy is enemy
             and self.voice_groups.get(voice.kind, "default") == group),
            None,
        )
        victim = same_enemy
        if victim is None and len(self._voices) >= self.max_voices:
            victim = min(self._voices, key=lambda voice: self.profiles[voice.kind][2])
        if victim is not None:
            victim_priority = self.profiles[victim.kind][2]
            replace_equal = self.replace_equal_priority and victim is same_enemy
            if victim_priority > priority or (victim_priority == priority and not replace_equal):
                return False
        channel = pygame.mixer.find_channel(False)
        if channel is None:
            return False
        if victim is not None:
            victim.channel.fadeout(75)
            self._voices.remove(victim)
        bag = self._bags.setdefault(kind, [])
        if not bag:
            bag.extend(range(len(variants)))
            random.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self._last.get(kind):
                bag[0], bag[-1] = bag[-1], bag[0]
        index = bag.pop()
        sound, headroom = variants[index]
        sound.set_volume(volume * headroom)
        voice = _Voice(channel, sound, kind, enemy)
        self._set_volume(voice)
        channel.play(sound, fade_ms=20)
        self._set_volume(voice)
        self._voices.append(voice)
        self._last[kind] = index
        self._cooldowns[cooldown_key] = now
        return True

    def update(self, player, floor, now, allow_aggro=True):
        if self._floor is not floor or self._player is not player:
            self.stop()
            self._floor, self._player = floor, player
            self._cooldowns.clear()
            self._alerted.clear()
            self._seen.clear()
        if floor is None or player.health <= 0 or pygame.mixer.get_init() is None:
            self.stop()
            return
        voices = []
        for voice in self._voices:
            interrupted = (
                voice.kind == "summon"
                and (voice.enemy.behavior_state is not EnemyBehaviorState.PREPARING_SUMMON
                     or voice.enemy.stun_turns > 0 or voice.enemy.possessed_by_summoner)
            ) or (
                voice.kind == "prepare"
                and (voice.enemy.behavior_state not in self.prepare_states
                     or voice.enemy.stun_turns > 0 or voice.enemy.possessed_by_summoner)
            )
            hidden = (voice.enemy.column, voice.enemy.row) not in floor.visible_cells
            if voice.active() and (interrupted or hidden or (voice.enemy.health <= 0 and voice.kind != "death")):
                voice.channel.fadeout(120)
            elif voice.active():
                self._set_volume(voice)
                voices.append(voice)
        self._voices = voices
        pending, self._pending = self._pending, []
        for due_at, kind, enemy in sorted(pending, key=lambda entry: -self.profiles[entry[1]][2]):
            if now < due_at:
                self._pending.append((due_at, kind, enemy))
            elif now - due_at <= 250 and (enemy.health > 0 or kind == "death"):
                played = self._play(kind, enemy, now)
                if not played and self.retry_pending:
                    self._pending.append((due_at, kind, enemy))
        if not allow_aggro or self._paused:
            return
        alerted = [
            enemy for enemy in floor.enemies
            if self.matches_enemy(enemy) and enemy.health > 0 and enemy.is_aggro
            and not enemy.is_summoned and not enemy.possessed_by_summoner
            and enemy.behavior_state is not EnemyBehaviorState.PREPARING_SUMMON
            and id(enemy) not in self._alerted and (enemy.column, enemy.row) in floor.visible_cells
        ]
        if alerted:
            enemy = min(alerted, key=lambda enemy: abs(enemy.column - floor.player_column) + abs(enemy.row - floor.player_row))
            self._play("aggro", enemy, now)
            self._alerted.update(id(enemy) for enemy in alerted)

    def play_events(self, events, player, floor):
        now = pygame.time.get_ticks()
        self.update(player, floor, now, allow_aggro=False)
        if floor is None or player.health <= 0:
            return
        enemies = {enemy.name: enemy for enemy in floor.enemies if self.matches_enemy(enemy)}
        candidates = {}
        for event in events:
            if any(event is previous for previous in self._seen):
                continue
            self._seen.append(event)
            kind, name = None, event.actor
            if event.type is GameEventType.DEATH:
                kind = "death"
            elif event.type is GameEventType.PREPARE_SUMMON:
                kind = "summon"
            elif event.type is GameEventType.PREPARE_ATTACK:
                kind = "prepare"
            elif event.type is GameEventType.ATTACK:
                kind = self.extra_sound_kind(event) or "attack"
            elif event.type is GameEventType.MOVE:
                kind = self.movement_sound_kind(event)
            elif event.type is GameEventType.HIT:
                name = event.target
                kind = self.extra_sound_kind(event)
                if kind is None and (event.amount or 0) > 0 and not event.data.get("blocked", False):
                    kind = "hurt"
            else:
                kind = self.extra_sound_kind(event)
            enemy = enemies.get(name)
            if enemy is None or kind not in self.profiles or (enemy.health <= 0 and kind != "death"):
                continue
            if kind == "summon":
                self._alerted.add(id(enemy))
            candidate_key = (name, self.voice_groups.get(kind, "default"))
            previous = candidates.get(candidate_key)
            if previous is None or self.profiles[kind][2] > self.profiles[previous[0]][2]:
                candidates[candidate_key] = (kind, enemy)
        ordered = sorted(candidates.values(), key=lambda candidate: (
            -self.profiles[candidate[0]][2],
            abs(candidate[1].column - floor.player_column) + abs(candidate[1].row - floor.player_row),
        ))
        for kind, enemy in ordered:
            due_at = {
                "hurt": enemy.hit_animation_started_at,
                "death": enemy.death_animation_started_at,
                "attack": enemy.attack_animation_started_at,
                "summon": enemy.summon_animation_started_at,
                "jump": enemy.movement_animation_started_at,
                "heal": enemy.attack_animation_started_at,
                "rebirth": enemy.summon_spawn_animation_started_at,
                "block": enemy.hit_animation_started_at,
            }.get(kind, now)
            if kind in self.attack_kinds:
                due_at = enemy.attack_animation_started_at
                due_at = max(now, due_at) + self.attack_delay_ms
            if due_at > now:
                self._pending.append((due_at, kind, enemy))
            else:
                played = self._play(kind, enemy, now)
                if not played and self.retry_pending:
                    self._pending.append((now, kind, enemy))
        self._pending = sorted(self._pending, key=lambda entry: (-self.profiles[entry[1]][2], entry[0]))[:16]
