from acts.act_two.bloody_altar import bloody_pact_is_available, confirm_bloody_pact
from acts.act_three.bloody_altar.catalog import LEGACY_PACTS


def available(player, identifier):
    return player.act_two.bloody_pact_id is None and bloody_pact_is_available(player, identifier)


def claim(game_state, altar, identifier):
    if altar["claimed"] or identifier not in {pact.id for pact in LEGACY_PACTS} or not available(game_state.player, identifier):
        return False
    game_state.bloody_altar_open = True
    game_state.bloody_altar_pending_id = identifier
    accepted = confirm_bloody_pact(game_state)
    if not accepted:
        from acts.act_two.bloody_altar import cancel_bloody_altar

        cancel_bloody_altar(game_state)
        return False
    altar["claimed"] = True
    return True
