from acts.act_three.items.keys import CRYPTA_KEY, KEYRING_ITEMS


PICKAXE = "pickaxe"
PENITENT_KEY = "penitent_key"
SPECIAL_ITEM_NAMES = {
    PICKAXE: "Pickaxe",
    PENITENT_KEY: "Penitent Seal",
    CRYPTA_KEY: "Crypt key",
    **{item: f"Keyring ({count}/3)" for count, item in enumerate(KEYRING_ITEMS)},
}
SPECIAL_ITEM_DESCRIPTIONS = {
    PICKAXE: "Required to mine ore. Keep it in your inventory.",
    PENITENT_KEY: "The Penitent Blade's seal to the last door.",
    CRYPTA_KEY: "Opens one locked crypt chest. Consumed on use.",
    **{item: "Holds up to 3 keys. Drag a loose key onto the ring." for item in KEYRING_ITEMS},
}
