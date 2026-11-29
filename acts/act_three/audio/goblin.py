from array import array
from collections import deque
from dataclasses import dataclass
import math
import random

import pygame
import resource_store as resources

from game.events import GameEventType
from game.state import EnemyBehaviorState


_DIRECTORY = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/goblin"
_PROFILES = {
    "aggro": (0.20, 1400, 0),
    "hurt": (0.18, 260, 2),
    "attack": (0.25, 180, 1),
    "death": (0.24, 220, 3),
    "summon": (0.28, 700, 4),
}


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


class GoblinSoundBank:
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
        for kind in _PROFILES:
            variants = []
            for path in resources.glob_resources(_DIRECTORY / kind, "*.mp3"):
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
        gain = self.master_volume / (1 + distance * 0.13)
        pan = max(-0.65, min(0.65, dx / 7))
        voice.channel.set_volume(gain * math.sqrt(1 - pan), gain * math.sqrt(1 + pan))

    def _play(self, kind, enemy, now):
        variants = self.sounds.get(kind)
        if not variants or self._paused or self.master_volume <= 0 or pygame.mixer.get_init() is None:
            return False
        if (enemy.column, enemy.row) not in self._floor.visible_cells:
            return False
        volume, cooldown, priority = _PROFILES[kind]
        if now - self._cooldowns.get(kind, -10000) < cooldown:
            return False
        self._voices = [voice for voice in self._voices if voice.active()]
        same_enemy = next((voice for voice in self._voices if voice.enemy is enemy), None)
        victim = same_enemy
        if victim is None and len(self._voices) >= 2:
            victim = min(self._voices, key=lambda voice: _PROFILES[voice.kind][2])
        if victim is not None and _PROFILES[victim.kind][2] >= priority:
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
        self._cooldowns[kind] = now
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
            )
            hidden = (voice.enemy.column, voice.enemy.row) not in floor.visible_cells
            if voice.active() and (interrupted or hidden or (voice.enemy.health <= 0 and voice.kind != "death")):
                voice.channel.fadeout(120)
            elif voice.active():
                self._set_volume(voice)
                voices.append(voice)
        self._voices = voices
        pending, self._pending = self._pending, []
        for due_at, kind, enemy in sorted(pending, key=lambda entry: -_PROFILES[entry[1]][2]):
            if now < due_at:
                self._pending.append((due_at, kind, enemy))
            elif now - due_at <= 250 and (enemy.health > 0 or kind == "death"):
                self._play(kind, enemy, now)
        if not allow_aggro or self._paused:
            return
        alerted = [
            enemy for enemy in floor.enemies
            if enemy.type == "goblin" and enemy.health > 0 and enemy.is_aggro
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
        enemies = {enemy.name: enemy for enemy in floor.enemies if enemy.type == "goblin"}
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
            elif event.type is GameEventType.ATTACK:
                kind = "attack"
            elif event.type is GameEventType.HIT and (event.amount or 0) > 0 and not event.data.get("blocked", False):
                kind, name = "hurt", event.target
            enemy = enemies.get(name)
            if enemy is None or kind is None or (enemy.health <= 0 and kind != "death"):
                continue
            if kind == "summon":
                self._alerted.add(id(enemy))
            previous = candidates.get(name)
            if previous is None or _PROFILES[kind][2] > _PROFILES[previous[0]][2]:
                candidates[name] = (kind, enemy)
        ordered = sorted(candidates.values(), key=lambda candidate: (
            -_PROFILES[candidate[0]][2],
            abs(candidate[1].column - floor.player_column) + abs(candidate[1].row - floor.player_row),
        ))
        for kind, enemy in ordered:
            due_at = {
                "hurt": enemy.hit_animation_started_at,
                "death": enemy.death_animation_started_at,
                "attack": enemy.attack_animation_started_at,
                "summon": enemy.summon_animation_started_at,
            }.get(kind, now)
            if due_at > now:
                self._pending.append((due_at, kind, enemy))
            else:
                self._play(kind, enemy, now)
        self._pending = sorted(self._pending, key=lambda entry: (-_PROFILES[entry[1]][2], entry[0]))[:16]
