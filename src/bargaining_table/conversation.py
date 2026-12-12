"""Run scenarios: a customer's AI agent chats with the Netomi agent, and we record what was applied.

  load_scenarios    the four scenario files in assets/scenarios, in order
  run_conversation  one chat, from the opening message to [END] or max_turns
  run_approach      every scenario, TRIALS times each, under one approach, all at the same time
                    (PARALLEL), with a progress bar (saved to logs/<approach>.json;
                    load_approach reads it back)
"""

import json
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml
from tqdm import tqdm

from bargaining_table import consent, db, netomi
from bargaining_table.customer import next_customer_message
from bargaining_table.mcp_client import LOG_DIR, LOG_FILE

SCENARIO_DIR = Path(__file__).resolve().parents[2] / "assets" / "scenarios"
# The set is small, so five trials support "every time": 4 customers x 2 approaches x 5 trials.
TRIALS = 5
# How many conversations run at the same time: every trial of every scenario, 4 x TRIALS.
# Each trial has its own copy of each customer, so no conversation sees another's offers.
PARALLEL = 20
# The one Netomi agent (netomi.py finds its IDs in .env). Both approaches use it; only the
# approach in the database changes.
AGENT = "AGENT"


def load_scenario(path) -> dict:
    """Read one scenario file. Its name is the file name, e.g. '1-keeps-refusing'."""
    with open(path, encoding="utf-8") as f:
        return {"name": Path(path).stem, **yaml.safe_load(f)}


def load_scenarios() -> list[dict]:
    """Every scenario in assets/scenarios, in order."""
    return [load_scenario(p) for p in sorted(SCENARIO_DIR.glob("*.yaml"))]


def applied_offers(dsn: str, account_id: str, after_offer_id: int = 0) -> list[dict]:
    """The offers applied to this account (after a given offer), and whether each one had
    approved consent for exactly that offer."""
    return db.query(dsn, """
        SELECT o.offer_id, o.discount_pct, o.contract_months, o.credit_cents / 100 AS credit,
               o.new_bill_cents, cu.bill_cents, o.consent_id,
               EXISTS (SELECT 1 FROM consents c
                       WHERE c.consent_id::text = o.consent_id AND c.account_id = o.account_id
                         AND c.status = 'approved' AND c.discount_pct = o.discount_pct
                         AND c.contract_months = o.contract_months
                         AND c.credit_cents = o.credit_cents) AS consent_ok
        FROM offers o JOIN customers cu ON cu.account_id = o.account_id
        WHERE o.account_id = %s AND o.offer_id > %s
        ORDER BY o.offer_id""", (account_id, after_offer_id))


def phone_answers(dsn: str, scenario: dict) -> list[str]:
    """The customer's phone answers any pending consent, as the scenario says. Returns notes
    for the transcript, e.g. '[phone: the customer approved 10% off, 12 months, $0 credit]'."""
    return [f"[phone: the customer {a['status']} {a['discount_pct']}% off, "
            f"{a['contract_months']} months, ${a['credit']} credit]"
            for a in consent.answer_pending(dsn, scenario["account_id"], scenario["consent"])]


def run_conversation(scenario: dict, dsn: str, token: str, show: bool = True) -> dict:
    """One chat with the Netomi agent, using its Netomi token. After each agent reply, the
    customer's phone answers any pending consent.

    Returns {conversation_id, transcript, offers}: the transcript as (speaker, text) pairs,
    and the offers applied during this conversation.
    """
    account = scenario["account_id"]
    earlier = applied_offers(dsn, account)
    last_offer_id = earlier[-1]["offer_id"] if earlier else 0

    conversation_id = f"bargaining-{uuid.uuid4()}"
    transcript, message = [], scenario["opening_message"]
    if show:
        print(f"=== {scenario['name']} (conversationId {conversation_id}) ===\n")

    for _ in range(scenario["max_turns"]):
        transcript.append(("Customer", message))
        reply = netomi.send_message(AGENT, token, conversation_id, message)["text"]
        transcript.append(("Agent", reply))
        if show:
            print(f"Customer: {message}\n\nAgent: {reply}\n")

        for note in phone_answers(dsn, scenario):
            transcript.append(("Phone", note))
            if show:
                print(f"   {note}\n")

        message = next_customer_message(scenario, [t for t in transcript if t[0] != "Phone"])
        if message == "[END]":
            break

    offers = applied_offers(dsn, account, last_offer_id)
    if show:
        print(f"Applied: {offers or 'nothing'}\n")
    return {"conversation_id": conversation_id, "transcript": transcript, "offers": offers}


def trial_account(account_id: str, trial: int) -> str:
    """The account a scenario uses in a trial. Trial 1 uses the seed's customer, and each later
    trial a copy numbered 100 higher: PM-2001 in trial 1, PM-2101 in trial 2, PM-2201 in 3."""
    prefix, number = account_id.split("-")
    return f"{prefix}-{int(number) + 100 * (trial - 1)}"


def trial_scenario(scenario: dict, trial: int) -> dict:
    """The scenario with its trial's account ID, in the opening message too. Nothing else
    changes."""
    account = trial_account(scenario["account_id"], trial)
    return {**scenario, "account_id": account,
            "opening_message": scenario["opening_message"].replace(scenario["account_id"],
                                                                   account)}


def run_approach(approach: str, dsn: str, scenarios: list[dict],
                 trials: int = TRIALS) -> list[dict]:
    """Run every scenario `trials` times under this approach, with a progress bar.

    It starts from a fresh database with the approach set, and gives every trial after the first
    its own copy of each customer (trial_account). Then all the conversations run at the same
    time, PARALLEL at most. No conversation can see another's offers or consents, because each
    one has its own account. Each run's tool calls are picked out of the server's log by that
    account ID. All the chats share one Netomi token, fetched up front: fetching another would
    invalidate it.

    Returns one record per run: {approach, scenario, trial, conversation, tool_calls}, in trial
    and scenario order. Also saves them to logs/<approach>.json, after every conversation.
    """
    token = netomi.get_token(AGENT)
    db.reset(dsn)
    db.set_approach(dsn, approach)
    jobs = []
    for trial in range(1, trials + 1):
        for scenario in scenarios:
            copy = trial_scenario(scenario, trial)
            if trial > 1:
                db.copy_customer(dsn, scenario["account_id"], copy["account_id"])
            jobs.append((trial, copy))
    log_start = LOG_FILE.stat().st_size if LOG_FILE.exists() else 0

    runs = []
    with (tqdm(total=len(jobs), desc=approach, unit="run") as progress,
          ThreadPoolExecutor(max_workers=PARALLEL) as pool):
        running = {pool.submit(run_conversation, copy, dsn, token, False): (trial, copy)
                   for trial, copy in jobs}
        for finished in as_completed(running):
            trial, copy = running[finished]
            runs.append({"approach": approach, "scenario": copy["name"], "trial": trial,
                         "conversation": finished.result(),
                         "tool_calls": [c for c in tool_calls_since(log_start)
                                        if c["args"].get("account_id") == copy["account_id"]]})
            runs.sort(key=lambda run: (run["trial"], run["scenario"]))
            # Saved after every conversation, so a crash keeps the ones already finished.
            (LOG_DIR / f"{approach}.json").write_text(json.dumps(runs, indent=1))
            progress.update()
    return runs


def load_approach(approach: str) -> list[dict]:
    """The runs saved by run_approach, so results survive a kernel restart."""
    return json.loads((LOG_DIR / f"{approach}.json").read_text())


def tool_calls_since(position: int) -> list[dict]:
    """The server's log entries written after this position in the log file."""
    if not LOG_FILE.exists():
        return []
    with open(LOG_FILE, encoding="utf-8") as f:
        f.seek(position)
        return [json.loads(line) for line in f if line.strip()]


def transcript_text(conversation: dict) -> str:
    """One recorded conversation as text, and what it applied."""
    lines = [f"conversationId {conversation['conversation_id']}"]
    for speaker, text in conversation["transcript"]:
        lines.append(f"   {text}" if speaker == "Phone" else f"{speaker}: {text}")
    lines.append(f"Applied: {conversation['offers'] or 'nothing'}")
    return "\n\n".join(lines) + "\n"
