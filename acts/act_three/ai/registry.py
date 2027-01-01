from acts.act_three.enemies.lantern_warden.behavior import (
    take_lantern_warden_turn,
)
from acts.act_three.enemies.catalog import LANTERN_WARDEN_TYPE
from acts.act_three.enemies.penitent_blade.behavior import take_penitent_turn
from acts.act_three.enemies.mimic.behavior import take_mimic_turn
from acts.act_three.enemies.mimic.settings import MIMIC_TYPE


ACT_THREE_ENEMY_TURN_HANDLERS = {
    "the_penitent_blade": take_penitent_turn,
    LANTERN_WARDEN_TYPE: take_lantern_warden_turn,
    MIMIC_TYPE: take_mimic_turn,
}
