from acts.act_three.enemies.lantern_warden.behavior import (
    take_lantern_warden_turn,
)
from acts.act_three.enemies.catalog import LANTERN_WARDEN_TYPE
from acts.act_three.enemies.penitent_blade import take_penitent_turn


ACT_THREE_ENEMY_TURN_HANDLERS = {
    "the_penitent_blade": take_penitent_turn,
    LANTERN_WARDEN_TYPE: take_lantern_warden_turn,
}
