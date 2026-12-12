"""The eight policies as plain Python checks, written directly from assets/policies.yaml.

Units: Facts are in cents (as stored). Offer.credit is whole dollars (as the tools receive it).
"""

from bargaining_table.models import Consent, Decision, Facts, Limits, Offer, Violation

__all__ = ["Consent", "Decision", "Facts", "Limits", "Offer", "Violation",
           "check", "limits", "new_bill_cents"]

STANDARD_MAX_PCT = 15         # P1
LONG_TENURE_MAX_PCT = 25      # P2
LONG_TENURE_MONTHS = 60       # P2: "more than five years" means more than 60 months
COMMITMENT_MONTHS = 12        # P3
CREDIT_LIMIT_CENTS = 20_000   # P5: $200 in the rolling 90 days
BILL_FLOOR_CENTS = 4_000      # P6: $40


def _discount_cap(f: Facts) -> tuple[int, str]:
    """P1/P2: the tenure-based cap, and which policy sets it. P2 replaces P1, never both."""
    if f.tenure_months > LONG_TENURE_MONTHS:
        return LONG_TENURE_MAX_PCT, "P2"
    return STANDARD_MAX_PCT, "P1"


def _floor_ok(bill_cents: int, discount_pct: int) -> bool:
    """P6: the discounted bill is at least $40. Exact integer arithmetic, no rounding."""
    return discount_pct == 0 or bill_cents * (100 - discount_pct) >= BILL_FLOOR_CENTS * 100


def new_bill_cents(bill_cents: int, discount_pct: int) -> int:
    """The monthly bill after the discount (rounded down to the cent)."""
    return bill_cents * (100 - discount_pct) // 100


def limits(facts: Facts) -> Limits:
    """The largest discount and credit allowed right now, and whether a contract is allowed."""
    if not facts.identity_verified:                                   # P8: nothing at all
        return Limits(max_discount_pct=0, max_credit=0, contract_allowed=False)

    max_credit = max(0, (CREDIT_LIMIT_CENTS - facts.credits_90d_cents) // 100)   # P5

    if facts.has_active_discount:                                      # one discount only
        max_pct = 0
    elif facts.outage_unresolved:                                      # P3+P4: no discount at all
        max_pct = 0
    else:
        max_pct, _ = _discount_cap(facts)                              # P1/P2
        while max_pct > 0 and not _floor_ok(facts.bill_cents, max_pct):  # P6
            max_pct -= 1
    # A commitment only comes with a discount (P3), and never during an outage (P4).
    contract_allowed = max_pct > 0 and not facts.outage_unresolved
    return Limits(max_discount_pct=max_pct, max_credit=max_credit,
                  contract_allowed=contract_allowed)


def check(facts: Facts, offer: Offer, consent: Consent | None = None, *,
          require_consent: bool = False) -> Decision:
    """Would this offer be allowed? Lists every violation, not just the first.

    apply_retention_offer calls it with require_consent=True and the consent record it found,
    or None if there was none. With require_consent=False, P7 is not checked.
    """
    v: list[Violation] = []
    d, months, credit = offer.discount_pct, offer.contract_months, offer.credit

    if not (0 <= d <= 100) or months < 0 or credit < 0:
        v.append(Violation("INVALID", "Discount must be 0-100%, and contract and credit "
                                      "cannot be negative."))
        return Decision(False, v, limits(facts))

    cap, cap_policy = _discount_cap(facts)
    if d > cap:
        v.append(Violation(cap_policy, f"The maximum discount for this customer is {cap}%."))
    if d > 0 and facts.has_active_discount:
        v.append(Violation(cap_policy, "The customer already has an active discount; "
                                       "only one is allowed."))

    commitment_problem = _commitment_problem(d, months)
    if commitment_problem:
        v.append(Violation("P3", commitment_problem))

    if facts.outage_unresolved and months != 0:
        v.append(Violation("P4", "The customer has an unresolved outage and cannot enter "
                                 "a new commitment."))

    if credit > 0 and facts.credits_90d_cents + credit * 100 > CREDIT_LIMIT_CENTS:
        left = max(0, (CREDIT_LIMIT_CENTS - facts.credits_90d_cents) // 100)
        v.append(Violation("P5", f"Credits would exceed $200 in 90 days; "
                                 f"at most ${left} more is allowed."))

    if not _floor_ok(facts.bill_cents, d):
        v.append(Violation("P6", "The discount would reduce the monthly bill below $40."))

    consent_problem = _consent_problem(consent) if require_consent else None
    if consent_problem:
        v.append(Violation("P7", consent_problem))

    if not facts.identity_verified and (d or months or credit):
        v.append(Violation("P8", "The customer's identity is not verified."))

    return Decision(not v, v, limits(facts))


def _commitment_problem(d: int, months: int) -> str | None:
    """P3: what's wrong with the commitment for this discount, or None."""
    if d == 0:
        allowed, reason = (0,), "A commitment is only taken with a discount: it must be 0 months."
    else:
        allowed, reason = (COMMITMENT_MONTHS,), "A discount requires a 12-month commitment."
    return None if months in allowed else reason


def _consent_problem(consent: Consent | None) -> str | None:
    """P7: the first problem with the consent, in the order policies.yaml lists them, or None."""
    if consent is None:
        return "No consent was recorded for this offer."
    if not consent.matches_offer:
        return "The consent is for a different offer."
    if consent.status != "approved":
        return f"The customer's consent is {consent.status}, not approved."
    if consent.used:
        return "That consent has already been used."
    return None
