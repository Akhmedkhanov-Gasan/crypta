from acts.act_three.enemies.balance import ACT_THREE_ENEMY_OVERRIDES
from acts.act_three.enemies.penitent_blade.settings import CONFIG as PENITENT_CONFIG
from acts.act_three.enemies.confessor.settings import CONFIG as CONFESSOR_CONFIG


LANTERN_WARDEN_TYPE = "lantern_warden"

ACT_THREE_ENEMY_TYPES = {
    "confessor": CONFESSOR_CONFIG,
    "the_penitent_blade": PENITENT_CONFIG,
    LANTERN_WARDEN_TYPE: {
        "display_name": "Lantern Warden",
        **ACT_THREE_ENEMY_OVERRIDES[LANTERN_WARDEN_TYPE],
        "is_unique": True,
        "color": (210, 164, 85),
        "sleeping_color": (120, 98, 65),
        "is_immobile": False,
        "footprint_width": 2,
        "footprint_height": 2,
    },
}
