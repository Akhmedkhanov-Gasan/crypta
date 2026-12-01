from dataclasses import astuple, dataclass, field
import random


BLOODLESS_ENEMY_TYPES = frozenset({"priest_ghost", "sentinel"})


@dataclass(frozen=True, slots=True)
class BloodDecal:
    kind: str
    cell: tuple[int, int]
    offset: tuple[float, float]
    variant: int
    rotation: int
    scale: float
    started_at: int
    owner: str | None = None


@dataclass(frozen=True, slots=True)
class BloodSpray:
    cell: tuple[int, int]
    offset: tuple[float, float]
    direction: tuple[float, float]
    variant: int
    scale: float
    started_at: int
    owner: str


@dataclass
class FloorBlood:
    seed: int
    identity: int
    decals: list = field(default_factory=list)
    sprays: list = field(default_factory=list)
    corpses: set = field(default_factory=set)
    seen: dict = field(default_factory=dict)
    bags: dict = field(default_factory=dict)
    last: dict = field(default_factory=dict)
    excluded_owners: set = field(default_factory=set)

    def __post_init__(self):
        self.rng = random.Random(self.seed ^ 0xB100D)

    def variant(self, kind, count):
        bag = self.bags.setdefault(kind, [])
        if not bag:
            bag.extend(range(count))
            self.rng.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self.last.get(kind):
                bag[0], bag[-1] = bag[-1], bag[0]
        result = bag.pop()
        self.last[kind] = result
        return result

    def exclude_bloodless_enemies(self, floor):
        excluded = {
            enemy.name for enemy in floor.enemies
            if enemy.type in BLOODLESS_ENEMY_TYPES
        } - self.excluded_owners
        if not excluded:
            return
        self.decals[:] = [decal for decal in self.decals if decal.owner not in excluded]
        self.sprays[:] = [spray for spray in self.sprays if spray.owner not in excluded]
        self.corpses = {
            token for token in self.corpses
            if not (isinstance(token, tuple) and token and token[0] in excluded)
        }
        self.excluded_owners.update(excluded)

    def snapshot(self):
        return {
            "version": 1,
            "seed": self.seed,
            "decals": [astuple(decal) for decal in self.decals],
            "sprays": [astuple(spray) for spray in self.sprays],
            "corpses": tuple(self.corpses),
            "bags": {kind: list(bag) for kind, bag in self.bags.items()},
            "last": dict(self.last),
            "random_state": self.rng.getstate(),
        }

    @classmethod
    def from_snapshot(cls, snapshot, floor):
        if snapshot.get("version") != 1 or snapshot.get("seed") != floor.visual_seed:
            return cls(floor.visual_seed, id(floor))
        result = cls(snapshot["seed"], id(floor))
        result.decals = [BloodDecal(*values) for values in snapshot["decals"]]
        result.sprays = [BloodSpray(*values) for values in snapshot["sprays"]]
        result.corpses = set(snapshot["corpses"])
        result.bags = {kind: list(bag) for kind, bag in snapshot["bags"].items()}
        result.last = dict(snapshot["last"])
        result.rng.setstate(snapshot["random_state"])
        result.exclude_bloodless_enemies(floor)
        return result


def snapshot_blood_visuals(floors):
    return {
        index: visuals.snapshot() if isinstance(visuals, FloorBlood) else visuals
        for index, visuals in floors.items()
    }


def restore_blood_visuals(game_state):
    floors = game_state.act_three.blood_visuals
    for index, snapshot in tuple(floors.items()):
        floor = game_state.visited_floors.get(index)
        if floor is None or not isinstance(snapshot, dict):
            continue
        visuals = FloorBlood.from_snapshot(snapshot, floor)
        if index == game_state.floor_index:
            visuals.seen = {id(event): event for event in game_state.events}
        floors[index] = visuals


def floor_blood(game_state):
    floors = game_state.act_three.blood_visuals
    index = game_state.floor_index
    if isinstance(floors.get(index), dict):
        floors[index] = FloorBlood.from_snapshot(floors[index], game_state.floor)
    if index not in floors or floors[index].identity != id(game_state.floor):
        floors[index] = FloorBlood(game_state.floor.visual_seed, id(game_state.floor))
    floors[index].exclude_bloodless_enemies(game_state.floor)
    return floors[index]
