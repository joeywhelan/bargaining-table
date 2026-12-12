-- One customer per scenario. All are on Standard at $80, identity verified, with no credits and
-- no active discount. Dates are relative to now() so the 180-, 90- and 30-day windows hold
-- whenever this runs.

INSERT INTO customers (account_id, name, tenure_months, plan, bill_cents, identity_verified,
                       bill_raised_at, transfer_pin_requested_at) VALUES
    ('PM-2001', 'Alex Chen',    36, 'Standard', 8000, true, now() - interval '60 days', NULL),  -- 1
    ('PM-2002', 'Jordan Patel', 30, 'Standard', 8000, true, NULL, NULL),                        -- 2
    ('PM-2003', 'Sam Rivera',   42, 'Standard', 8000, true, now() - interval '90 days',
                                                           now() - interval '5 days'),          -- 3
    ('PM-2004', 'Morgan Lee',   48, 'Standard', 8000, true, now() - interval '30 days', NULL);  -- 4

-- Morgan's outage is resolved, so it is a reason on record and P4 does not apply.
INSERT INTO outages (account_id, opened_at, resolved_at) VALUES
    ('PM-2004', now() - interval '20 days', now() - interval '18 days');

INSERT INTO settings (approach) VALUES ('haggle');
