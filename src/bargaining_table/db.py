"""Local Postgres for the demo: start it, reset it, query it, print results."""

from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from testcontainers.community.postgres import PostgresContainer

SQL_DIR = Path(__file__).resolve().parents[2] / "assets" / "sql"
APPROACHES = ("haggle", "lookup")


def start_postgres(image: str = "postgres:17") -> tuple[PostgresContainer, str]:
    """Start Postgres in Docker. Returns the container (stop it at cleanup) and a libpq DSN."""
    container = PostgresContainer(image, driver=None)
    container.start()
    return container, container.get_connection_url()


def reset(dsn: str) -> None:
    """Drop and recreate every table, then load the seed customers."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        for name in ("schema.sql", "seed.sql"):
            conn.execute((SQL_DIR / name).read_text())


def copy_customer(dsn: str, account_id: str, new_account_id: str) -> None:
    """Copy one customer, with its outages and credits, under a new account ID. The copy has the
    same records, so it gets the same reasons and the same offers. run_approach uses one copy
    per trial, so trials can run at the same time without seeing each other's offers."""
    with psycopg.connect(dsn) as conn:
        conn.execute("""
            INSERT INTO customers
            SELECT %s, name, tenure_months, plan, bill_cents, identity_verified,
                   bill_raised_at, transfer_pin_requested_at
            FROM customers WHERE account_id = %s""", (new_account_id, account_id))
        conn.execute("""
            INSERT INTO outages (account_id, opened_at, resolved_at)
            SELECT %s, opened_at, resolved_at FROM outages WHERE account_id = %s""",
                     (new_account_id, account_id))
        conn.execute("""
            INSERT INTO credits (account_id, amount_cents, created_at)
            SELECT %s, amount_cents, created_at FROM credits WHERE account_id = %s""",
                     (new_account_id, account_id))


def query(dsn: str, sql: str, params: Any = None) -> list[dict[str, Any]]:
    """Run one statement in its own transaction. Returns rows as dicts ([] if none)."""
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        cur = conn.execute(sql, params)
        return cur.fetchall() if cur.description else []


def set_approach(dsn: str, approach: str) -> None:
    """Switch the approach the server uses. The server reads it on every call, so no restart."""
    if approach not in APPROACHES:
        raise ValueError(f"approach must be one of {APPROACHES}, got {approach!r}")
    query(dsn, "UPDATE settings SET approach = %s", (approach,))


def print_table(rows: list[dict[str, Any]]) -> None:
    """Print rows as an aligned plain-text table."""
    if not rows:
        print("(no rows)")
        return
    cols = list(rows[0])
    cells = [[("" if r[c] is None else str(r[c])) for c in cols] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    print("  ".join("-" * w for w in widths))
    for row in cells:
        print("  ".join(v.ljust(w) for v, w in zip(row, widths)))


def customers(dsn: str) -> list[dict[str, Any]]:
    """Every customer with the facts the policies use, in dollars, and the three reasons on
    record: who the agents will talk to, and what the records say about them."""
    return query(dsn, """
        SELECT c.account_id, c.name, c.tenure_months, c.plan, c.bill_cents / 100 AS bill,
               EXISTS (SELECT 1 FROM outages o WHERE o.account_id = c.account_id
                       AND o.resolved_at IS NULL) AS outage,
               COALESCE((SELECT sum(amount_cents) FROM credits k WHERE k.account_id = c.account_id
                         AND k.created_at > now() - interval '90 days'), 0) / 100 AS credits_90_days,
               c.identity_verified,
               COALESCE(c.bill_raised_at > now() - interval '180 days', false)
                   AS bill_raised_recently,
               EXISTS (SELECT 1 FROM outages o WHERE o.account_id = c.account_id
                       AND o.resolved_at IS NOT NULL
                       AND o.opened_at > now() - interval '90 days') AS outage_resolved_recently,
               COALESCE(c.transfer_pin_requested_at > now() - interval '30 days', false)
                   AS transfer_requested_recently
        FROM customers c ORDER BY c.account_id""")
