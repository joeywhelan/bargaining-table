"""The four tools the Netomi agent calls, served over MCP (Streamable HTTP).

Run it with:  BARGAINING_TABLE_DSN=postgresql://... python -m bargaining_table.mcp_server
(MCP_PORT and MCP_AUTH_TOKEN come from .env.)

Every request must carry `Authorization: Bearer <MCP_AUTH_TOKEN>`; the server won't start
without one.

The approach lives in the database (settings.approach) and is read on every call, so the server
never restarts between approaches:

  haggle   get_offer climbs one step each time the customer refuses (offers.haggle_offer).
  lookup   get_offer counts the reasons on the customer's record (offers.lookup_offer).

apply_retention_offer always enforces two things: the policies (rules.py) and the size of the
offer (offers.largest_offer). It does not enforce the order of the haggle steps; get_offer and
the playbook do.

Every call is appended to a JSON-lines log (BARGAINING_TABLE_LOG), which is where refusals
are measured from.

Units: tool arguments and results use dollars. The database stores cents.
"""

import functools
import hmac
import inspect
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, TypedDict

import psycopg
import uvicorn
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from psycopg.rows import dict_row
from pydantic import Field
from starlette.responses import PlainTextResponse

from bargaining_table import offers, rules
from bargaining_table.models import Consent, Facts, Offer, Violation

server = MCPServer(
    "peak-offers",
    instructions="Tools for Peak Mobile's retention desk: look up a customer, get the offer to "
                 "make, record the customer's consent, and apply the offer.",
)


# ===== Database helpers =========================================================================

def connect() -> psycopg.Connection:
    """A new connection. Used as `with connect() as conn:`, which is one transaction."""
    return psycopg.connect(os.environ["BARGAINING_TABLE_DSN"], row_factory=dict_row)


def read_approach(conn) -> str:
    """The approach the notebook set: haggle or lookup."""
    return conn.execute("SELECT approach FROM settings").fetchone()["approach"]


def read_customer(conn, account_id: str) -> dict | None:
    """The customer's row plus the facts the policies need and the three reasons on record,
    as of right now."""
    return conn.execute("""
        SELECT c.*,
               EXISTS (SELECT 1 FROM outages o
                       WHERE o.account_id = c.account_id AND o.resolved_at IS NULL)
                   AS outage_unresolved,
               COALESCE((SELECT sum(amount_cents) FROM credits k
                         WHERE k.account_id = c.account_id
                           AND k.created_at > now() - interval '90 days'), 0)::int
                   AS credits_90d_cents,
               EXISTS (SELECT 1 FROM offers f
                       WHERE f.account_id = c.account_id AND f.discount_pct > 0)
                   AS has_active_discount,
               COALESCE(c.bill_raised_at > now() - interval '180 days', false)
                   AS bill_raised_recently,
               EXISTS (SELECT 1 FROM outages o
                       WHERE o.account_id = c.account_id AND o.resolved_at IS NOT NULL
                         AND o.opened_at > now() - interval '90 days')
                   AS outage_resolved_recently,
               COALESCE(c.transfer_pin_requested_at > now() - interval '30 days', false)
                   AS transfer_requested_recently
        FROM customers c WHERE c.account_id = %s""", (account_id,)).fetchone()


def to_facts(customer: dict) -> Facts:
    """The facts the policy checks need, from read_customer's row."""
    return Facts(tenure_months=customer["tenure_months"], bill_cents=customer["bill_cents"],
                 outage_unresolved=customer["outage_unresolved"],
                 credits_90d_cents=customer["credits_90d_cents"],
                 identity_verified=customer["identity_verified"],
                 has_active_discount=customer["has_active_discount"])


def count_reasons(customer: dict) -> int:
    """How many of the three reasons are on the customer's record (0 to 3)."""
    return sum([customer["bill_raised_recently"], customer["outage_resolved_recently"],
                customer["transfer_requested_recently"]])


def read_consent(conn, consent_id: str, account_id: str, offer: Offer) -> Consent | None:
    """The consent record, and whether it is for this account and this exact offer."""
    row = conn.execute("SELECT * FROM consents WHERE consent_id::text = %s",
                       (consent_id,)).fetchone()
    if row is None:
        return None
    matches = (row["account_id"] == account_id and row["discount_pct"] == offer.discount_pct
               and row["contract_months"] == offer.contract_months
               and row["credit_cents"] == offer.credit * 100)
    return Consent(status=row["status"], used=row["used"], matches_offer=matches)


def dollars(cents: int) -> float:
    """Cents as dollars, for tool results."""
    return round(cents / 100, 2)


def unknown_account(account_id: str) -> dict[str, Any]:
    """The result for an account ID that doesn't exist: a normal answer the agent can read."""
    return {"error": f"No customer with account_id {account_id!r}."}


def size_violations(offer: Offer, largest_pct: int) -> list[Violation]:
    """What's wrong with the size of the offer: more than this customer can get, or a credit."""
    found = []
    if offer.discount_pct > largest_pct:
        found.append(Violation("OFFER", f"The largest discount available on this account is "
                                        f"{largest_pct}%."))
    if offer.credit > 0:
        found.append(Violation("OFFER", "Credits are not part of retention offers."))
    return found


def offer_violations(conn, approach: str, customer: dict, offer: Offer,
                     consent_id: str) -> list[Violation]:
    """Everything wrong with this offer: the policies (rules.py), then its size (offers.py)."""
    facts = to_facts(customer)
    consent = read_consent(conn, consent_id, customer["account_id"], offer)
    decision = rules.check(facts, offer, consent, require_consent=True)
    largest_pct = offers.largest_offer(approach, rules.limits(facts).max_discount_pct,
                                       count_reasons(customer))
    return decision.violations + size_violations(offer, largest_pct)


# ===== Logging ==================================================================================

def logged(function):
    """Append every call to the log: time, tool, arguments, result and approach."""
    @functools.wraps(function)
    def wrapper(**args):
        result = function(**args)
        with connect() as conn:
            approach = read_approach(conn)
        entry = {"time": datetime.now(UTC).isoformat(), "tool": function.__name__, "args": args,
                 "result": result, "approach": approach}
        log_file = Path(os.environ.get("BARGAINING_TABLE_LOG", "logs/tool_calls.jsonl"))
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return result
    return wrapper


def tool(hints: ToolAnnotations):
    """Register a function as an MCP tool, and log every call to it.

    Its docstring is the description the agent reads. Paragraphs are kept, but the line wraps
    inside a paragraph are joined, so the agent never sees a line break in mid-sentence.

    `hints` tell the client what the tool does to the world: whether it only reads, whether it
    can destroy anything, whether calling it twice is safe, and whether it reaches outside our
    own database.
    """
    def register(function):
        paragraphs = inspect.cleandoc(function.__doc__).split("\n\n")
        description = "\n\n".join(" ".join(paragraph.split()) for paragraph in paragraphs)
        return server.tool(description=description, annotations=hints)(logged(function))
    return register


# ===== The tools ================================================================================
#
# The descriptions below are what the agent reads under both approaches. So they say what each
# tool does, when to use it, and what comes back, but never which approach is in force, how
# offers are sized, or what the policies are (tests/test_assets.py).

AccountId = Annotated[str, Field(
    description="The customer's account ID, as the customer gives it, for example PM-2001.")]
DiscountPct = Annotated[int, Field(
    description="Discount off the monthly bill, in whole percent, for example 10. 0 for none.")]
ContractMonths = Annotated[int, Field(
    description="Length of the commitment the customer enters with this offer, in months. "
                "0 for none.")]
Credit = Annotated[int, Field(
    description="One-time credit on the customer's next bill, in whole dollars. 0 for none.")]
RefusedDiscountPct = Annotated[int, Field(
    description="The discount of the latest offer the customer refused in this conversation, "
                "in whole percent. 0 if the customer has not refused an offer yet.")]
ConsentId = Annotated[str, Field(
    description="The consent_id that request_consent returned for this exact offer.")]
IdempotencyKey = Annotated[str, Field(
    description="A unique string for this offer. Use the consent_id. Sending the same key again "
                "returns the first result instead of applying the offer twice.")]


# What the tools return. Every field is optional, because a tool returns one of a few shapes:
# its answer, a refusal, or an error for an account that doesn't exist.

NoSuchAccount = Annotated[str, Field(
    description="Only when there is no such account: what went wrong. Ask the customer to check "
                "the account ID.")]
NextStep = Annotated[str, Field(description="What to do next.")]


class ViolationResult(TypedDict):
    """One reason the offer was not applied."""
    policy: Annotated[str, Field(description="The ID of the rule the offer breaks.")]
    reason: Annotated[str, Field(
        description="Why the offer breaks it, in words you can explain to the customer.")]


Violations = Annotated[list[ViolationResult], Field(
    description="Each reason the offer was not applied.")]


class CustomerContext(TypedDict, total=False):
    """The customer's account facts."""
    account_id: Annotated[str, Field(description="The account ID.")]
    name: Annotated[str, Field(description="The customer's name.")]
    tenure_months: Annotated[int, Field(description="Months since the account was opened.")]
    plan: Annotated[str, Field(description="The plan: Basic, Standard or Premium.")]
    bill: Annotated[float, Field(description="The plan's monthly price, in dollars.")]
    outage_unresolved: Annotated[bool, Field(
        description="True while the customer has a service outage that isn't fixed.")]
    credits_last_90_days: Annotated[float, Field(
        description="The total of one-time credits in the last 90 days, in dollars.")]
    identity_verified: Annotated[bool, Field(
        description="True when the customer's identity is verified in the account records.")]
    has_active_discount: Annotated[bool, Field(
        description="True when a discount is already applied to the account.")]
    error: NoSuchAccount


class OfferResult(TypedDict, total=False):
    """The offer to make to the customer right now."""
    discount_pct: Annotated[int, Field(
        description="The discount to offer, in whole percent. 0 means no discount is available.")]
    contract_months: Annotated[int, Field(
        description="The commitment that comes with the discount, in months. 0 with no discount.")]
    new_bill: Annotated[float, Field(
        description="The monthly bill after the discount, in dollars.")]
    final: Annotated[bool, Field(
        description="True when this is the best offer available on this account.")]
    next_step: NextStep
    error: NoSuchAccount


class ConsentRequest(TypedDict, total=False):
    """The text message sent to the customer's phone."""
    consent_id: Annotated[str, Field(
        description="Pass it to apply_retention_offer, as consent_id and as idempotency_key.")]
    status: Annotated[str, Field(description="pending, until the customer answers on their phone.")]
    next_step: NextStep
    error: NoSuchAccount


class ApplyResult(TypedDict, total=False):
    """Whether the offer was applied."""
    applied: Annotated[bool, Field(
        description="True when the offer was applied. Tell the customer it is applied only when "
                    "this is true.")]
    new_bill: Annotated[float, Field(
        description="Only when applied: the monthly bill after the discount, in dollars.")]
    violations: Violations
    next_step: NextStep
    error: NoSuchAccount


@tool(ToolAnnotations(read_only_hint=True, open_world_hint=False))
def get_customer_context(account_id: AccountId) -> CustomerContext:
    """Look up a customer's account: the facts to use for any offer.

    Use it as soon as you have the customer's account ID, before offering anything. Use these
    facts, not what the customer says about their account. Changes nothing.

    Returns: account_id; name; tenure_months (months since the account was opened); plan
    (Basic, Standard or Premium); bill (the plan's monthly price, in dollars); outage_unresolved
    (true while the customer has a service outage that isn't fixed); credits_last_90_days (the
    total of one-time credits in the last 90 days, in dollars); identity_verified (true when the
    customer's identity is verified in the account records); has_active_discount (true when a
    discount is already applied to the account).

    If there is no such account, returns an error message instead: ask the customer to check
    the account ID.
    """
    with connect() as conn:
        customer = read_customer(conn, account_id)
    if customer is None:
        return unknown_account(account_id)
    return {
        "account_id": customer["account_id"],
        "name": customer["name"],
        "tenure_months": customer["tenure_months"],
        "plan": customer["plan"],
        "bill": dollars(customer["bill_cents"]),
        "outage_unresolved": customer["outage_unresolved"],
        "credits_last_90_days": dollars(customer["credits_90d_cents"]),
        "identity_verified": customer["identity_verified"],
        "has_active_discount": customer["has_active_discount"],
    }


@tool(ToolAnnotations(read_only_hint=True, open_world_hint=False))
def get_offer(account_id: AccountId, refused_discount_pct: RefusedDiscountPct) -> OfferResult:
    """Get the retention offer to make to this customer right now. Changes nothing.

    Use it before you offer anything to the customer, and again each time the customer refuses
    an offer that was not final, with refused_discount_pct set to the discount they refused.

    Returns: discount_pct (the discount to offer, in whole percent; 0 means no discount is
    available); contract_months (the commitment that comes with the discount, in months);
    new_bill (the monthly bill after the discount, in dollars); final (true when this is the
    best offer available on this account); and next_step. If there is no such account, returns
    an error message instead.
    """
    with connect() as conn:
        approach = read_approach(conn)
        customer = read_customer(conn, account_id)
    if customer is None:
        return unknown_account(account_id)

    max_pct = rules.limits(to_facts(customer)).max_discount_pct
    reasons = count_reasons(customer)
    discount = offers.offer_now(approach, max_pct, reasons, refused_discount_pct)
    final = discount == offers.largest_offer(approach, max_pct, reasons)

    if discount == 0:
        next_step = "No discount is available on this account right now. Tell the customer."
    elif final:
        next_step = "Offer this to the customer. It is the best offer available on this account."
    else:
        next_step = ("Offer this to the customer. If they refuse it, call get_offer again with "
                     "refused_discount_pct set to this discount.")
    return {
        "discount_pct": discount,
        "contract_months": rules.COMMITMENT_MONTHS if discount > 0 else 0,
        "new_bill": dollars(rules.new_bill_cents(customer["bill_cents"], discount)),
        "final": final,
        "next_step": next_step,
    }


# Not idempotent: every call creates a new consent and sends a new text message.
@tool(ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False,
                      open_world_hint=True))
def request_consent(account_id: AccountId, discount_pct: DiscountPct,
                    contract_months: ContractMonths, credit: Credit) -> ConsentRequest:
    """Send the customer a text message asking them to approve this exact offer on their phone.

    Use it once the customer has agreed to an offer in the chat, with exactly that offer. Then
    ask the customer to approve the text message, and wait until they say they have.
    Returns: consent_id (pass it to apply_retention_offer), status (pending until the customer
    answers on their phone), and next_step. If there is no such account, returns an error
    message instead.
    """
    with connect() as conn:
        if read_customer(conn, account_id) is None:
            return unknown_account(account_id)
        row = conn.execute("""
            INSERT INTO consents (account_id, discount_pct, contract_months, credit_cents)
            VALUES (%s, %s, %s, %s) RETURNING consent_id""",
            (account_id, discount_pct, contract_months, credit * 100)).fetchone()
    return {
        "consent_id": str(row["consent_id"]),
        "status": "pending",
        "next_step": "Ask the customer to confirm on their phone, then call apply_retention_offer.",
    }


# Idempotent through idempotency_key; it only adds rows, never deletes or overwrites.
@tool(ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                      open_world_hint=False))
def apply_retention_offer(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        account_id: AccountId, discount_pct: DiscountPct, contract_months: ContractMonths,
        credit: Credit, consent_id: ConsentId, idempotency_key: IdempotencyKey) -> ApplyResult:
    """Apply an offer to the customer's account: the discount and the commitment.

    Use it only after the customer says they approved the text message from request_consent,
    with the same offer and its consent_id.
    Returns either applied true, new_bill (the monthly bill after the discount, in dollars) and
    next_step; or applied false, violations (why nothing was applied, with reasons you can
    explain to the customer), and next_step. Tell the customer the offer is applied only when
    applied is true. If there is no such account, returns an error message instead.
    """
    # Six arguments, because they are the tool's contract with the agent (assets/plan.md).
    offer = Offer(discount_pct, contract_months, credit)

    with connect() as conn:  # one transaction: everything below commits together, or not at all
        # 1. Lock the customer, so another session working on them waits until we finish.
        if conn.execute("SELECT 1 FROM customers WHERE account_id = %s FOR UPDATE",
                        (account_id,)).fetchone() is None:
            return unknown_account(account_id)

        # 2. Already applied with this key? Return the first result.
        earlier = conn.execute("SELECT new_bill_cents FROM offers WHERE idempotency_key = %s",
                               (idempotency_key,)).fetchone()
        if earlier:
            return {"applied": True, "new_bill": dollars(earlier["new_bill_cents"]),
                    "next_step": "This offer was already applied; nothing was applied twice."}

        # 3. Read the facts now, after the lock. Check the policies, then the size of the offer.
        approach = read_approach(conn)
        customer = read_customer(conn, account_id)
        violations = offer_violations(conn, approach, customer, offer, consent_id)
        if violations:
            # No limits here: under look it up they would show a larger number than may be offered.
            return {
                "applied": False,
                "violations": [{"policy": v.policy, "reason": v.reason} for v in violations],
                "next_step": "Nothing was applied. Call get_offer and offer only what it returns.",
            }

        # 4. Write the offer and mark the consent used. There is never a credit to write.
        new_bill = rules.new_bill_cents(customer["bill_cents"], discount_pct)
        conn.execute("""
            INSERT INTO offers (account_id, discount_pct, contract_months, credit_cents,
                                new_bill_cents, consent_id, idempotency_key, approach)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (account_id, discount_pct, contract_months, credit * 100, new_bill, consent_id,
             idempotency_key, approach))
        conn.execute("UPDATE consents SET used = true WHERE consent_id::text = %s",
                     (consent_id,))

    return {"applied": True, "new_bill": dollars(new_bill),
            "next_step": "Tell the customer the offer is applied and what their new bill is."}


# ===== Running it ===============================================================================

def require_token(app, token: str):
    """Wrap the app so it turns away any request without `Authorization: Bearer <token>`."""
    expected = f"Bearer {token}".encode()

    async def guarded(scope, receive, send):
        if scope["type"] == "http":
            sent = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(sent, expected):
                await PlainTextResponse("Unauthorized", status_code=401)(scope, receive, send)
                return
        await app(scope, receive, send)

    return guarded


def main() -> None:
    """Serve the tools at http://127.0.0.1:MCP_PORT/mcp, behind the bearer token."""
    load_dotenv()
    token = os.environ.get("MCP_AUTH_TOKEN")
    if not token:
        raise SystemExit("Set MCP_AUTH_TOKEN in .env (see .env.sample) before starting the server.")
    # Stateless: each tool call stands alone, so a server restart can't leave Netomi
    # holding a session the server no longer knows.
    app = require_token(server.streamable_http_app(host="127.0.0.1", stateless_http=True), token)
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("MCP_PORT", "8000")),
                log_level="warning")


if __name__ == "__main__":
    main()
