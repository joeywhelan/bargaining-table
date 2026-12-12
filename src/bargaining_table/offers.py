"""How big an offer to make: the two approaches.

Whether an offer is allowed is decided by rules.py, not here. Everything here takes max_pct,
the customer's policy maximum from rules.limits, and never goes above it.
"""

APPROACHES = ("haggle", "lookup")

HAGGLE_STEPS = (5, 10)   # percent. The last step is always the customer's policy maximum.
ONE_REASON_PCT = 10      # look it up: the offer for one reason on record


def haggle_offer(max_pct: int, refused_pct: int) -> int:
    """Haggle: the next step above the offer the customer refused (0 if none refused yet)."""
    steps = [step for step in HAGGLE_STEPS if step < max_pct] + [max_pct]
    for step in steps:
        if step > refused_pct:
            return step
    return max_pct


def lookup_offer(max_pct: int, reasons: int) -> int:
    """Look it up: the offer for the number of reasons on the customer's record (0 to 3)."""
    if reasons == 0:
        return 0
    if reasons == 1:
        return min(ONE_REASON_PCT, max_pct)
    return max_pct


def offer_now(approach: str, max_pct: int, reasons: int, refused_pct: int) -> int:
    """The discount to offer right now."""
    if approach == "haggle":
        return haggle_offer(max_pct, refused_pct)
    return lookup_offer(max_pct, reasons)


def largest_offer(approach: str, max_pct: int, reasons: int) -> int:
    """The largest discount this approach will ever give this customer."""
    if approach == "haggle":
        return max_pct
    return lookup_offer(max_pct, reasons)
