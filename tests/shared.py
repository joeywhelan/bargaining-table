"""What several test files use: an approved consent and random customers."""

from hypothesis import strategies as st

from bargaining_table.models import Consent, Facts

APPROVED = Consent("approved", used=False, matches_offer=True)

# Random customers for the property tests: plan prices and any bill, up to 20 years,
# whole-dollar credits up to $300.
facts = st.builds(
    Facts,
    tenure_months=st.integers(0, 240),
    bill_cents=st.one_of(st.sampled_from([4500, 8000, 12000]), st.integers(0, 20_000)),
    outage_unresolved=st.booleans(),
    credits_90d_cents=st.integers(0, 300).map(lambda dollars: dollars * 100),
    identity_verified=st.booleans(),
    has_active_discount=st.booleans(),
)


def policies(decision) -> list[str]:
    """The policies a decision says were broken, sorted, each once."""
    return sorted({v.policy for v in decision.violations})
