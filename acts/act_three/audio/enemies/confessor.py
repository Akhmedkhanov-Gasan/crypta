import math
import random

import resource_store as resources

from acts.act_three.audio.enemies.base import EnemySoundBank
from acts.act_three.enemies.confessor.settings import LINES
from game.events import GameEventType


ROOT = resources.PROJECT_ROOT / "assets/audio/sounds_act_3"
DIRECTORY = ROOT / "enemies/confessor"


class ConfessorSoundBank(EnemySoundBank):
    enemy_type = "confessor"
    directory = DIRECTORY
    sound_directories = {
        "explosion": DIRECTORY / "shadow_explosion",
        "rage": DIRECTORY / "control_rage",
        "torture": DIRECTORY / "shadow_torture",
        "prisoner": ROOT / "npcs/prisoner/warning",
        "prisoner_pain": ROOT / "npcs/prisoner/torture",
        "chains": DIRECTORY / "control_rage",
        "fracture": DIRECTORY / "shadow_explosion",
        "obscure": DIRECTORY / "shadow_torture",
        "rush": DIRECTORY / "attack",
    }
    profiles = {
        "attack": (.43, 100, 5), "explosion": (.42, 180, 5),
        "hurt": (.36, 260, 2), "death": (.50, 1400, 10),
        "rage": (.43, 1600, 7), "torture": (.25, 3200, 3),
        "prisoner": (.48, 1100, 8), "chains": (.38, 800, 5),
        "prisoner_pain": (.20, 6500, 4),
        "fracture": (.45, 700, 6), "obscure": (.32, 1200, 5), "rush": (.32, 600, 5),
    }
    voice_groups = {
        "attack": "attack", "explosion": "attack", "hurt": "pain", "death": "death",
        "rage": "control", "torture": "torture", "prisoner": "prisoner",
        "prisoner_pain": "prisoner",
        "chains": "chains", "fracture": "fracture", "obscure": "spell", "rush": "rush",
    }
    max_voices = 8
    per_enemy_cooldowns = True
    replace_equal_priority = True
    attack_kinds = ("attack", "explosion")
    attack_delay_ms = 90
    distance_rolloff = .065

    def __init__(self, sounds):
        super().__init__(sounds)
        self._encounter = None
        self._scene = None
        self._cues = set()
        self._fracture = None
        self._next_torture = 0
        self._next_pain = 0

    def extra_sound_kind(self, event):
        if event.type is GameEventType.ATTACK and event.data.get("mode") in ("grasp", "vortex"):
            return "explosion"
        return None

    def _set_volume(self, voice):
        encounter = self._floor.confessor_encounter
        if encounter is None:
            return super()._set_volume(voice)
        position = encounter["home"] if voice.kind in ("prisoner", "prisoner_pain", "chains", "torture", "obscure", "fracture") else (voice.enemy.column, voice.enemy.row)
        dx = position[0] - self._floor.player_column
        dy = position[1] - self._floor.player_row
        gain = self.master_volume / (1 + math.hypot(dx, dy) * self.distance_rolloff)
        pan = max(-.55, min(.55, dx / 9))
        voice.channel.set_volume(gain * math.sqrt(1 - pan), gain * math.sqrt(1 + pan))

    def update(self, player, floor, now, allow_aggro=True):
        super().update(player, floor, now, allow_aggro=False)
        encounter = floor.confessor_encounter if floor is not None else None
        if encounter is not self._encounter:
            self._encounter = encounter
            self._scene = None
            self._cues.clear()
            self._fracture = None
            self._next_torture = now
            self._next_pain = now + random.randint(1800, 3500)
        if encounter is None or player.health <= 0 or self._paused:
            return
        enemy = encounter["enemy"]
        scene = encounter["scene"]
        if scene != self._scene:
            self._scene = scene
            self._cues.clear()
        elapsed = encounter["elapsed"]
        cues = []
        if scene in LINES:
            cues.append(("prisoner", 200))
        if scene in ("separate", "release"):
            cues.append(("explosion", 120))
        elif scene in ("resist", "recapture"):
            cues.extend((("rage", 100), ("rush", 900 if scene == "resist" else 300)))
        elif scene == "chain_pull":
            cues.append(("chains", 200))
        elif scene == "obscure":
            cues.append(("obscure", 350))
        elif scene == "death":
            if any(voice.kind == "death" and voice.active() for voice in self._voices):
                self._cues.add("death")
            cues.append(("death", 0))
        for kind, offset in cues:
            if kind not in self._cues and elapsed >= offset and self._play(kind, enemy, now):
                self._cues.add(kind)
        opened = encounter.get("fracture_opened_at")
        if opened is not None and opened != self._fracture:
            self._fracture = opened
            if 0 <= now - opened < 700:
                self._play("fracture", enemy, now)
        attached = encounter["phase"] in ("torment", "warned", "capture") and scene not in ("separate", "release", "resist", "recapture")
        if attached and enemy.health > 0 and now >= self._next_torture:
            if self._play("torture", enemy, now):
                self._next_torture = now + random.randint(5200, 7800)
        speaking = scene in LINES and elapsed < 1800
        if enemy.health > 0 and not speaking and now >= self._next_pain:
            if not any(voice.active() and voice.kind == "prisoner" for voice in self._voices):
                if self._play("prisoner_pain", enemy, now):
                    interval = (7000, 11500) if attached else (14000, 22000)
                    self._next_pain = now + random.randint(*interval)
