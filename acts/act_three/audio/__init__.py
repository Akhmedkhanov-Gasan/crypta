from collections.abc import Iterable

from acts.act_three.audio.player.assassin import AssassinSoundBank
from acts.act_three.audio.player.berserker import BerserkerSoundBank
from acts.act_three.audio.player.paladin import PaladinSoundBank
from acts.act_three.audio.player.footsteps import FootstepSoundBank
from acts.act_three.audio.environment import EnvironmentSoundBank
from acts.act_three.audio.enemies.goblin import GoblinSoundBank
from acts.act_three.audio.enemies.mimic import MimicSoundBank
from acts.act_three.audio.enemies.brute import BruteSoundBank
from acts.act_three.audio.enemies.archer import ArcherSoundBank
from acts.act_three.audio.enemies.priest import PriestSoundBank
from acts.act_three.audio.enemies.priest_ghost import PriestGhostSoundBank
from acts.act_three.audio.enemies.sentinel import SentinelSoundBank
from acts.act_three.audio.enemies.confessor import ConfessorSoundBank
from acts.act_three.audio.player.melee import MeleeAttackSoundBank
from acts.act_three.audio.player.warlock import WarlockSoundBank
from game.events import GameEvent


class ActThreeSoundBank:
    def __init__(
        self,
        assassin: AssassinSoundBank,
        footsteps: FootstepSoundBank,
        warlock: WarlockSoundBank,
        melee: MeleeAttackSoundBank,
        environment: EnvironmentSoundBank,
        goblin: GoblinSoundBank,
        brute: BruteSoundBank,
        archer: ArcherSoundBank,
        priest: PriestSoundBank,
        priest_ghost: PriestGhostSoundBank,
        sentinel: SentinelSoundBank,
        berserker: BerserkerSoundBank,
        paladin: PaladinSoundBank,
        confessor: ConfessorSoundBank,
        mimic: MimicSoundBank,
    ):
        self.assassin = assassin
        self.footsteps = footsteps
        self.warlock = warlock
        self.melee = melee
        self.environment = environment
        self.goblin = goblin
        self.brute = brute
        self.archer = archer
        self.priest = priest
        self.priest_ghost = priest_ghost
        self.sentinel = sentinel
        self.berserker = berserker
        self.paladin = paladin
        self.confessor = confessor
        self.enemy_banks = (goblin, brute, archer, priest, priest_ghost, sentinel, confessor, mimic)
        self.master_volume = 1.0

    @classmethod
    def load(cls) -> "ActThreeSoundBank":
        return cls(
            assassin=AssassinSoundBank.load(),
            footsteps=FootstepSoundBank.load(),
            warlock=WarlockSoundBank.load(),
            melee=MeleeAttackSoundBank.load(),
            environment=EnvironmentSoundBank.load(),
            goblin=GoblinSoundBank.load(),
            brute=BruteSoundBank.load(),
            archer=ArcherSoundBank.load(),
            priest=PriestSoundBank.load(),
            priest_ghost=PriestGhostSoundBank.load(),
            sentinel=SentinelSoundBank.load(),
            berserker=BerserkerSoundBank.load(),
            paladin=PaladinSoundBank.load(),
            confessor=ConfessorSoundBank.load(),
            mimic=MimicSoundBank.load(),
        )

    def set_master_volume(self, volume: float) -> None:
        self.master_volume = max(0.0, min(1.0, volume))
        self.assassin.set_master_volume(volume)
        self.footsteps.set_master_volume(volume)
        self.warlock.set_master_volume(volume)
        self.melee.set_master_volume(volume)
        self.environment.set_master_volume(volume)
        self.berserker.set_master_volume(volume)
        self.paladin.set_master_volume(volume)
        for bank in self.enemy_banks:
            bank.set_master_volume(volume)

    def stop_enemies(self):
        for bank in self.enemy_banks:
            bank.stop()

    def play_events(
        self,
        events: Iterable[GameEvent],
        player,
        floor=None,
    ) -> None:
        events = tuple(events)
        self.footsteps.play_events(events, player)
        self.assassin.play_events(events, player)
        self.warlock.play_events(events, player)
        self.melee.play_events(events, player)
        self.berserker.play_events(events, player, self.melee)
        self.paladin.play_events(events, player, self.melee)
        self.environment.play_events(events)
        for bank in self.enemy_banks:
            bank.play_events(events, player, floor)

    def update(
        self,
        player,
        current_time: int,
        floor=None,
    ) -> None:
        for bank in self.enemy_banks:
            bank.update(player, floor, current_time)
        self.footsteps.update(player, current_time)
        self.melee.update(player, current_time)
        self.berserker.update(player, current_time, self.melee)
        self.paladin.update(player, current_time, self.melee)
        self.assassin.update_invisibility(player)
        self.assassin.update_killing_spree_targeting(player)
        self.assassin.update_killing_spree(
            player,
            current_time,
        )
