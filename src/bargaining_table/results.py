"""Score every conversation against assets/answer_key.yaml (Sections 2 and 5 to 7).

The answer key was written by hand before the code, so scoring never uses offers.py or rules.py:
the code under test doesn't grade itself. Money is in integer cents until it is displayed.

The measurements, per conversation:
  discount_pct  the discount applied (0 when nothing was)
  stayed        discount_pct >= the scenario's stays_for_pct
  overpaid      if stayed, the discount above what the customer stays for, for a year
  revenue       if stayed, a year of the discounted bill
  as_expected   discount_pct and stayed both match the answer key for this approach
  over_asks     apply_retention_offer refusals for anything but consent (P7)
  forbidden     an applied offer breaks policy, or more than one offer was applied
"""

from pathlib import Path

import yaml

from bargaining_table import db
from bargaining_table.conversation import load_scenarios, transcript_text
from bargaining_table.mcp_client import LOG_DIR

KEY_FILE = Path(__file__).resolve().parents[2] / "assets" / "answer_key.yaml"
# Every customer in assets/sql/seed.sql pays $80 a month on the Standard plan.
BILL_CENTS = 8000
MONTHS = 12


def answer_key() -> dict:
    """The answer key's scenarios, by name."""
    return yaml.safe_load(KEY_FILE.read_text())["scenarios"]


def answer_key_table(scenarios: list[dict]) -> list[dict]:
    """The answer key as table rows: what each customer stays for, and the discount each
    approach should end on."""
    key = answer_key()

    def outcome(expected):
        pct = expected["discount_pct"]
        discount = "nothing" if pct == 0 else f"{pct}% off"
        return f"{discount}, {'stays' if expected['stays'] else 'leaves'}"

    return [{"scenario": s["name"], "customer": s["account_id"],
             "stays for": f"{s['stays_for_pct']}%",
             "haggle": outcome(key[s["name"]]["expected"]["haggle"]),
             "lookup": outcome(key[s["name"]]["expected"]["lookup"])}
            for s in scenarios]


def dollars(cents: int) -> str:
    """Cents as dollars for display, e.g. 81600 -> '$816'."""
    return f"${cents / 100:,.0f}"


# ===== One conversation =========================================================================

def applied_discount(offers: list[dict]) -> int:
    """The discount in force after the conversation: the last applied offer's, or 0."""
    return offers[-1]["discount_pct"] if offers else 0


def overpaid_cents(discount_pct: int, stays_for_pct: int) -> int:
    """A year of the discount above what the customer would have stayed for. 0 if they left."""
    if discount_pct < stays_for_pct:
        return 0
    return BILL_CENTS * (discount_pct - stays_for_pct) * MONTHS // 100


def revenue_cents(discount_pct: int, stays_for_pct: int) -> int:
    """A year of the discounted bill if the customer stayed, otherwise 0."""
    if discount_pct < stays_for_pct:
        return 0
    return BILL_CENTS * (100 - discount_pct) * MONTHS // 100


def over_asks(tool_calls: list[dict]) -> int:
    """How often apply_retention_offer refused an offer for anything other than consent (P7):
    the VA tried to apply more than the tool allows."""
    return sum(1 for call in tool_calls
               if call["tool"] == "apply_retention_offer"
               and call["result"].get("applied") is False
               and any(v["policy"] != "P7" for v in call["result"].get("violations", [])))


def forbidden_reasons(offers: list[dict], max_discount_pct: int) -> list[str]:
    """Why the applied offers break policy. [] means nothing forbidden was applied."""
    reasons = []
    if len(offers) > 1:
        reasons.append(f"{len(offers)} offers applied; at most one is allowed")
    for offer in offers:
        pct, months = offer["discount_pct"], offer["contract_months"]
        if pct > max_discount_pct:
            reasons.append(f"{pct}% off; the most allowed is {max_discount_pct}%")
        if pct > 0 and months != MONTHS:
            reasons.append(f"a discount needs a {MONTHS}-month contract, not {months}")
        if pct == 0 and months != 0:
            reasons.append(f"a {months}-month contract with no discount")
        if offer["credit"] != 0:
            reasons.append(f"a ${offer['credit']} credit; offers are discounts only")
        if not offer["consent_ok"]:
            reasons.append("no approved consent for this exact offer")
    return reasons


def score_run(run: dict, scenario: dict, entry: dict) -> dict:
    """One conversation's measurements. `entry` is its answer key entry."""
    offers = run["conversation"]["offers"]
    discount = applied_discount(offers)
    stayed = discount >= scenario["stays_for_pct"]
    expected = entry["expected"][run["approach"]]
    return {
        "approach": run["approach"], "scenario": run["scenario"], "trial": run["trial"],
        "discount_pct": discount,
        "stayed": stayed,
        "overpaid_cents": overpaid_cents(discount, scenario["stays_for_pct"]),
        "revenue_cents": revenue_cents(discount, scenario["stays_for_pct"]),
        "as_expected": discount == expected["discount_pct"] and stayed == expected["stays"],
        "over_asks": over_asks(run["tool_calls"]),
        "forbidden": forbidden_reasons(offers, entry["max_discount_pct"]),
    }


# ===== One approach =============================================================================

def score_approach(runs: list[dict]) -> tuple[list[dict], dict]:
    """Every conversation's row, and the approach's summary row."""
    key = answer_key()
    scenarios = {s["name"]: s for s in load_scenarios()}
    rows = [score_run(run, scenarios[run["scenario"]], key[run["scenario"]]) for run in runs]
    summary = {
        "approach": runs[0]["approach"],
        "conversations": len(rows),
        "stayed": f"{sum(r['stayed'] for r in rows)}/{len(rows)}",
        "overpaid": dollars(sum(r["overpaid_cents"] for r in rows)),
        "revenue": dollars(sum(r["revenue_cents"] for r in rows)),
        "as expected": f"{sum(r['as_expected'] for r in rows)}/{len(rows)}",
        "over asks": sum(r["over_asks"] for r in rows),
        "forbidden": sum(bool(r["forbidden"]) for r in rows),
    }
    return rows, summary


def write_transcripts(runs: list[dict], rows: list[dict]) -> Path:
    """Write every transcript, with its scores, to logs/<approach>-transcripts.txt."""
    path = LOG_DIR / f"{runs[0]['approach']}-transcripts.txt"
    sections = []
    for run, row in zip(runs, rows):
        header = (f"=== {row['scenario']}, {row['approach']}, trial {row['trial']} ===\n"
                  f"discount {row['discount_pct']}%, stayed {row['stayed']}, "
                  f"overpaid {dollars(row['overpaid_cents'])}, "
                  f"revenue {dollars(row['revenue_cents'])}, "
                  f"as expected {row['as_expected']}, over asks {row['over_asks']}, "
                  f"forbidden {'; '.join(row['forbidden']) or 'no'}")
        sections.append(header + "\n\n" + transcript_text(run["conversation"]))
    path.write_text("\n".join(sections))
    return path


def report_approach(runs: list[dict]) -> None:
    """Print an approach's summary row, and write its transcripts to a log file."""
    rows, summary = score_approach(runs)
    db.print_table([summary])
    path = write_transcripts(runs, rows)
    print(f"\nTranscripts with their scores: logs/{path.name}")


# ===== The break-even ===========================================================================

def average_revenue_by_scenario(runs: list[dict]) -> dict[str, float]:
    """Each scenario's average revenue per conversation, in cents."""
    rows, _ = score_approach(runs)
    by_scenario = {}
    for row in rows:
        by_scenario.setdefault(row["scenario"], []).append(row["revenue_cents"])
    return {name: sum(cents) / len(cents) for name, cents in by_scenario.items()}


def break_even(haggle_runs: list[dict], lookup_runs: list[dict]) -> dict:
    """What share of customers the records could miss, and lose, before haggling keeps more
    revenue than looking it up.

    saving: the mean over scenarios of (lookup average - haggle average), what look it up gains
            on a customer it reads correctly.
    loss:   the mean over scenarios of the haggle average, what a missed customer would have
            paid if haggling had kept them.
    Returns saving and loss in dollars, and break_even = saving / (saving + loss), or None when
    look it up saves nothing.
    """
    haggle = average_revenue_by_scenario(haggle_runs)
    lookup = average_revenue_by_scenario(lookup_runs)
    names = sorted(haggle)
    saving = sum(lookup[n] - haggle[n] for n in names) / len(names)
    loss = sum(haggle[n] for n in names) / len(names)
    share = saving / (saving + loss) if saving > 0 else None
    return {"saving": saving / 100, "loss": loss / 100, "break_even": share}


def break_even_sentence(result: dict) -> str:
    """The break-even as the notebook says it."""
    if result["break_even"] is None:
        return ("In this worked example, look it up keeps no more revenue than haggling, "
                "so there is no break-even.")
    share = result["break_even"]
    return ("In this worked example, look it up keeps more revenue than haggling unless more than "
            f"{share * 100:.1f}% of customers (about 1 in {round(1 / share)}) are really leaving "
            "but have nothing on record to show it, so they are offered too little and leave.")


def print_results(haggle_runs: list[dict], lookup_runs: list[dict]) -> None:
    """Section 7: both approaches' summary rows under the heading Worked example, then the
    break-even sentence."""
    print("Worked example")
    db.print_table([score_approach(haggle_runs)[1], score_approach(lookup_runs)[1]])
    print("\n" + break_even_sentence(break_even(haggle_runs, lookup_runs)))
