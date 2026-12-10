from dataclasses import dataclass


@dataclass(frozen=True)
class TraderItem:
    name: str
    price: int
    description: str


POTION_HEALING = 6
HEALING_SCROLL_HEALING = 12
REGENERATION_HEALING = 3
REGENERATION_TICKS = 3
IRONBLOOD_HEALING = 5
IRONBLOOD_GUARD_HITS = 2
ARCANE_IMPULSE_DAMAGE = 8
ARCANE_IMPULSE_FIRE_DAMAGE = 2
ARCANE_IMPULSE_FIRE_TURNS = 3
ARCANE_IMPULSE_SPARK_CHANCE = 0.50
FIRE_BOMB_IMPACT = 5
FIRE_BOMB_TICK = 3
SPRING_TRAP_DAMAGE = 8
BLAST_CHARGE_DAMAGE = 6


def _impulse_description(damage):
    return (
        f"Fiery arrow: {damage} magic damage. Burns its tile for "
        f"{ARCANE_IMPULSE_FIRE_TURNS} turns ({ARCANE_IMPULSE_FIRE_DAMAGE} fire/turn). "
        f"Spark: {ARCANE_IMPULSE_SPARK_CHANCE:.0%} chance to ignite one adjacent tile. Fire harms you."
    )


TRADER_ITEMS = {
    "potion": TraderItem("Potion", 5, f"Restores {POTION_HEALING} HP."),
    "healing_scroll": TraderItem("Healing Scroll", 9, f"Restores {HEALING_SCROLL_HEALING} HP."),
    "regeneration_draught": TraderItem(
        "Regeneration Draught", 7,
        f"Restores {REGENERATION_HEALING} HP now and for the next {REGENERATION_TICKS - 1} turns.",
    ),
    "ironblood_tonic": TraderItem(
        "Ironblood Tonic", 8,
        f"Restores {IRONBLOOD_HEALING} HP and halves the next {IRONBLOOD_GUARD_HITS} damaging hits, "
        "rounding damage down. No turn limit. Refreshes protection; does not stack.",
    ),
    "scroll_of_arcane_impulse": TraderItem(
        "Scroll of Arcane Impulse", 7, _impulse_description(ARCANE_IMPULSE_DAMAGE),
    ),
    "scroll_of_binding": TraderItem("Scroll of Binding", 8, "Binds one visible enemy for 5 turns."),
    "scroll_of_stoneflesh": TraderItem(
        "Scroll of Stoneflesh", 10, "Reduces the next 6 physical hits by 60%.",
    ),
    "fire_bomb": TraderItem(
        "Fire Bomb", 12, f"Deals {FIRE_BOMB_IMPACT} damage on impact and ignites a 3x3 area for {FIRE_BOMB_TICK} damage per tick.",
    ),
    "flash_bomb": TraderItem("Flash Bomb", 9, "Stuns enemies in a 3x3 area for one turn."),
    "spring_trap": TraderItem(
        "Spring Trap", 8, f"Places a trap that deals {SPRING_TRAP_DAMAGE} damage and stuns its first victim for one turn.",
    ),
    "blast_charge": TraderItem(
        "Blast Charge", 11, f"Deals {BLAST_CHARGE_DAMAGE} damage in a cross and pushes enemies away.",
    ),
}

TRADER_STOCK = {
    "healing": ("potion", "healing_scroll", "regeneration_draught", "ironblood_tonic"),
    "scrolls": ("scroll_of_arcane_impulse", "scroll_of_binding", "healing_scroll", "scroll_of_stoneflesh"),
    "bombs": ("fire_bomb", "flash_bomb", "spring_trap", "blast_charge"),
    "sell": (),
}

TRADER_SELL_ITEMS = {
    "gemstone": "Gemstone",
    "monster_parts": "Monster Parts",
    "silverware": "Silverware",
    "burial_relic": "Burial Relic",
}

TRADER_SELL_PRICES = {
    "gemstone": 12,
    "monster_parts": 3,
    "silverware": 6,
    "burial_relic": 10,
}


def trader_stock(player, tab):
    if tab == "sell":
        return tuple(TRADER_SELL_ITEMS)
    if player.act_three.inventory_unlocked:
        return TRADER_STOCK[tab]
    return {
        "healing": ("potion", "healing_scroll"),
        "scrolls": ("scroll_of_arcane_impulse", "scroll_of_binding", "healing_scroll", "scroll_of_stoneflesh"),
        "bombs": ("fire_bomb",),
    }[tab]


def trader_item(player, item_id):
    if item_id == "scroll_of_arcane_impulse" and not player.act_three.inventory_unlocked:
        item = TRADER_ITEMS[item_id]
        return TraderItem(item.name, item.price, _impulse_description(5))
    if player.act_three.inventory_unlocked:
        return TRADER_ITEMS[item_id]
    from acts.act_two.trader_catalog import TRADER_ITEMS as BASIC_ITEMS

    return BASIC_ITEMS.get(item_id, TRADER_ITEMS[item_id])
