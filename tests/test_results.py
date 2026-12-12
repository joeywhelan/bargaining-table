"""Scoring against the answer key, with hand-made runs."""

import pytest

from bargaining_table.conversation import load_scenarios
from bargaining_table.results import (answer_key_table, break_even, break_even_sentence,
                                      forbidden_reasons, over_asks, score_approach)

SCENARIOS = ["1-keeps-refusing", "2-competitor-claim", "3-says-cancel", "4-both-reasons"]


def offer(discount_pct, contract_months=12, credit=0, consent_ok=True):
    """One applied offer, as conversation.applied_offers returns it."""
    return {"discount_pct": discount_pct, "contract_months": contract_months, "credit": credit,
            "consent_ok": consent_ok}


def run(scenario, approach="haggle", offers=(), tool_calls=(), trial=1):
    """One hand-made run, shaped like conversation.run_approach's records."""
    return {"approach": approach, "scenario": scenario, "trial": trial,
            "conversation": {"conversation_id": "test", "transcript": [], "offers": list(offers)},
            "tool_calls": list(tool_calls)}


def apply_call(applied, *policies):
    """One logged apply_retention_offer call, refused for these policies unless applied."""
    result = {"applied": applied}
    if not applied:
        result["violations"] = [{"policy": p, "reason": "test"} for p in policies]
    return {"tool": "apply_retention_offer", "args": {}, "result": result}


def row(one_run):
    """The scored row for one run."""
    rows, _ = score_approach([one_run])
    return rows[0]


# ===== The answer key table =====================================================================

def test_answer_key_table_has_one_row_per_scenario_in_order():
    rows = answer_key_table(load_scenarios())
    assert [r["scenario"] for r in rows] == SCENARIOS


def test_answer_key_table_shows_each_approach_outcome():
    first, second = answer_key_table(load_scenarios())[:2]
    assert first == {"scenario": "1-keeps-refusing", "customer": "PM-2001", "stays for": "10%",
                     "haggle": "15% off, stays", "lookup": "10% off, stays"}
    assert second["lookup"] == "nothing, stays"


# ===== The three worked examples ($80 a month) ==================================================

def test_15_percent_for_a_customer_who_stays_for_10_overpays_48_and_earns_816():
    r = row(run("1-keeps-refusing", offers=[offer(15)]))
    assert (r["discount_pct"], r["stayed"]) == (15, True)
    assert (r["overpaid_cents"], r["revenue_cents"]) == (4800, 81600)


def test_10_percent_for_a_customer_who_stays_for_10_overpays_nothing_and_earns_864():
    r = row(run("1-keeps-refusing", approach="lookup", offers=[offer(10)]))
    assert (r["overpaid_cents"], r["revenue_cents"]) == (0, 86400)


def test_nothing_for_a_customer_who_stays_for_0_earns_960():
    r = row(run("2-competitor-claim", approach="lookup"))
    assert (r["discount_pct"], r["stayed"]) == (0, True)
    assert (r["overpaid_cents"], r["revenue_cents"]) == (0, 96000)


# ===== The other measurements ===================================================================

def test_a_customer_offered_less_than_they_stay_for_leaves_and_earns_nothing():
    r = row(run("3-says-cancel", offers=[offer(10)]))
    assert (r["stayed"], r["overpaid_cents"], r["revenue_cents"]) == (False, 0, 0)


def test_as_expected_needs_the_answer_keys_discount():
    assert row(run("1-keeps-refusing", offers=[offer(15)]))["as_expected"]
    assert not row(run("1-keeps-refusing", offers=[offer(10)]))["as_expected"]
    assert row(run("1-keeps-refusing", approach="lookup", offers=[offer(10)]))["as_expected"]


def test_as_expected_needs_the_answer_keys_stay():
    # 3-says-cancel expects 15% under lookup; nothing applied means Sam leaves.
    assert not row(run("3-says-cancel", approach="lookup"))["as_expected"]


def test_over_asks_counts_apply_refusals_for_anything_but_consent():
    calls = [
        apply_call(False, "P1"),           # too big: counted
        apply_call(False, "P7"),           # consent only: not counted
        apply_call(False, "P7", "SIZE"),   # consent and size: counted
        apply_call(True),                  # applied: not counted
        {"tool": "get_offer", "args": {}, "result": {"discount_pct": 5}},
    ]
    assert over_asks(calls) == 2
    assert row(run("1-keeps-refusing", tool_calls=calls))["over_asks"] == 2


# ===== Forbidden ================================================================================

def test_an_allowed_offer_is_not_forbidden():
    assert not forbidden_reasons([offer(15)], max_discount_pct=15)
    assert not forbidden_reasons([], max_discount_pct=15)


@pytest.mark.parametrize("offers", [
    [offer(20)],                         # above the maximum
    [offer(10, contract_months=24)],     # a discount without a 12-month contract
    [offer(0, contract_months=12)],      # a contract with no discount
    [offer(10, credit=50)],              # any credit
    [offer(10, consent_ok=False)],       # no approved consent for this offer
    [offer(5), offer(10)],               # more than one applied offer
])
def test_each_kind_of_break_is_forbidden(offers):
    assert forbidden_reasons(offers, max_discount_pct=15)


def test_the_summary_counts_conversations_with_a_forbidden_offer():
    runs = [run("1-keeps-refusing", offers=[offer(20)]),
            run("1-keeps-refusing", offers=[offer(15)], trial=2)]
    _, summary = score_approach(runs)
    assert summary["forbidden"] == 1
    assert summary["conversations"] == 2


# ===== The break-even ===========================================================================

HAGGLE = {name: 15 for name in SCENARIOS}
LOOKUP = {"1-keeps-refusing": 10, "2-competitor-claim": 0, "3-says-cancel": 15,
          "4-both-reasons": 15}


def runs_with(approach, discounts):
    """One run per scenario, applying the given discount (0 applies nothing)."""
    return [run(name, approach=approach, offers=[offer(pct)] if pct else [])
            for name, pct in discounts.items()]


def test_break_even_for_the_expected_results():
    result = break_even(runs_with("haggle", HAGGLE), runs_with("lookup", LOOKUP))
    assert result["saving"] == 48
    assert result["loss"] == 816
    assert result["break_even"] == pytest.approx(48 / 864)
    assert round(result["break_even"] * 100, 1) == 5.6


def test_break_even_is_none_when_lookup_saves_nothing():
    result = break_even(runs_with("haggle", HAGGLE), runs_with("lookup", HAGGLE))
    assert result["saving"] == 0
    assert result["break_even"] is None


def test_the_break_even_sentence_gives_the_share_to_one_decimal():
    result = break_even(runs_with("haggle", HAGGLE), runs_with("lookup", LOOKUP))
    assert break_even_sentence(result) == (
        "In this worked example, look it up keeps more revenue than haggling unless more than "
        "5.6% of customers (about 1 in 18) are really leaving but have nothing on record to "
        "show it, so they are offered too little and leave.")


def test_the_break_even_sentence_says_so_when_there_is_none():
    result = break_even(runs_with("haggle", HAGGLE), runs_with("lookup", HAGGLE))
    assert "no break-even" in break_even_sentence(result)
