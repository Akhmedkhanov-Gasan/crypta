from acts.act_two.state import RunePuzzlePhase, TreasuryTrialPhase


def restore_progress(player, floor, previous):
    old_treasury = previous.treasury_room if previous is not None else None
    if old_treasury is not None and old_treasury.phase is not TreasuryTrialPhase.DORMANT:
        player.act_three.treasury_trap_seen = True
    altar = floor.act_three_bloody_altar
    if altar is not None and altar.get("legacy"):
        old = previous.bloody_altar if previous is not None else None
        from acts.act_three.bloody_altar.catalog import PACTS_BY_ID

        current = PACTS_BY_ID.get(player.act_three.altar_pact_id)
        altar["claimed"] = bool(old is not None and old.claimed or player.act_two.bloody_pact_id
                                or current is not None and current.precursor is not None)
        if floor.bloody_altar is not None:
            floor.bloody_altar.claimed = altar["claimed"]
    pedestal = floor.act_three_revisit.get("pedestal")
    if pedestal is None:
        return
    old = previous.rune_room if previous is not None else None
    claimed = bool(player.selected_rune_id or player.act_two.bloody_pact_id == "broken_seal"
                   or player.act_three.altar_pact_id == "shattered_seal"
                   or old is not None and old.phase is not RunePuzzlePhase.DORMANT)
    pedestal["claimed"] = claimed
    pedestal["activated"] = set(range(3)) if claimed else set(old.activated_runes) if old is not None else set()
