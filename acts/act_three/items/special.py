from acts.act_three.items.keys import CRYPTA_KEY, KEYRING_ITEMS


PICKAXE = "pickaxe"
PENITENT_KEY = "penitent_key"
HEART_OF_THE_DEPTHS = "heart_of_the_depths"
SPECIAL_ITEM_NAMES = {
    "guild_seal": "Guild Seal",
    PICKAXE: "Pickaxe",
    PENITENT_KEY: "Penitent Seal",
    HEART_OF_THE_DEPTHS: "Heart of the Depths",
    CRYPTA_KEY: "Crypt key",
    **{item: f"Keyring ({count}/3)" for count, item in enumerate(KEYRING_ITEMS)},
}
SPECIAL_ITEM_DESCRIPTIONS = {
    "guild_seal": "The trader's lost guild seal. Return it to him. Its return magic no longer works in Act III.",
    PICKAXE: "Required to mine ore. Keep it in your inventory.",
    PENITENT_KEY: "The Penitent Blade's seal to the last door.",
    HEART_OF_THE_DEPTHS: "A rare substance used for the fifth tempering.",
    CRYPTA_KEY: "Opens one locked crypt chest. Consumed on use.",
    **{item: "Holds up to 3 keys. Drag a loose key onto the ring." for item in KEYRING_ITEMS},
}
