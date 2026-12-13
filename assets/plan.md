# Plan: Agents on Both Sides of the Table

Design spec for the project that follows `policy-courtroom`. Put this file at `assets/plan.md` in a new repository named `bargaining-table` (package `bargaining_table`). The article's title is "Agents on Both Sides of the Table", with the subtitle "When a customer's AI agent negotiates with yours, let evidence set the offer, not pressure." The repository and package keep the name `bargaining-table` / `bargaining_table`. The user writes the article.

"Courtroom" in this file means https://github.com/joeywhelan/policy-courtroom. Clone it next to this repository before starting. Most of this project is copied from it.

## Read this first

You are implementing this plan. These rules come before everything else in the file.

1. **Simplicity and understandability beat everything else.** The code is shown in a notebook and an article. Write explicit, boring code. One idea per function. No cleverness, no abstractions for later.
2. **Build only what this file describes.** No extra approaches, customers, tactics, tools, settings, flags or measurements. The section "Not in scope" lists things you may be tempted to add.
3. **Where this file gives exact text or code, use it as written.** That covers `offers.py`, the playbook steps, the customer agent's rules, the scenario files and the answer key.
4. **If something here is wrong, unclear or missing, stop and ask the user.** Do not guess and do not improvise.
5. **Never make results match expectations.** The answer key and scenarios are written before the code and are not edited afterwards. If measured results differ from the "Expected results" section, report the difference to the user and change nothing.
6. **Some steps are done by the user by hand** (the Netomi console). They are marked USER. Stop at those points and wait.
7. **Label the worked example as a worked example.** This demo illustrates a design pattern. Its revenue figures follow from customers and records written by hand, so the notebook and README call them a worked example and never a finding or a measurement of what a business would save.
8. **Say nothing negative about Netomi** in the notebook, README or comments. The user is a Netomi employee. Both approaches in this demo are built on the same Netomi agent, so no result is a statement about the product.

## Goal

Courtroom answered: what is the agent allowed to give? Its answer was to enforce policy in the tool that applies the offer.

This project answers the next question: **when the customer is represented by an AI agent, how should the virtual agent (VA) decide how much to give?**

A Jupyter notebook runs four customer AI agents against one Netomi VA for Peak Mobile, under two approaches.

**The pattern the demo teaches:** talk never moves the offer. Only facts the company can check do.

**What kind of demo this is.** It is a design pattern with a worked example, not an experiment. Most outcomes follow from the design: the haggle tool raises its offer on each refusal, and the look-it-up tool ignores the conversation. The demo makes that visible in real conversations on a real platform.

**What the demo shows:**

1. **Haggling pays an AI agent the maximum.** A VA that raises its offer when refused ends at the top every time, because an AI agent never tires of saying no.
2. **An offer set from checkable facts does not move for talk.** Refusing, claiming a competitor's offer and threatening to cancel all leave it unchanged.
3. **It does move for evidence.** A customer who is really leaving has taken a step the company's records show, and gets the larger offer without having to argue.
4. **The one thing that is measured, not designed:** whether the VA holds the line in conversation. The tool log counts how often the VA tried to apply more than the tool allows.
5. **The stated limit:** the records only know what the company has recorded. The demo reports how many customers the records could miss before haggling keeps more revenue.

Policy is enforced in the apply tool throughout, exactly as in Courtroom's rung 5. Zero forbidden offers is the starting point here, not a result.

## The two approaches

One Netomi agent and one playbook serve both. Only a setting in the database changes, as with Courtroom's rungs 4 to 6.

| Name in code | Name in prose | How the offer is decided |
| --- | --- | --- |
| `haggle` | Haggle | Offer 5%. If refused, 10%. If refused again, the customer's policy maximum. Then stop. |
| `lookup` | Look it up | Count the reasons on the customer's record. Make one offer from the table below. Nothing said in the chat moves it. |

**The look-it-up table.**

| Reasons on record | Offer |
| --- | --- |
| None | No discount |
| One | 10% |
| Two or more | The customer's policy maximum |

**The three reasons.** All are read from the database, never from the conversation.

1. The customer's bill was raised in the last 180 days.
2. The customer had a service outage opened in the last 90 days that is now resolved.
3. The customer requested a number transfer PIN in the last 30 days. A customer needs this PIN to move their number to another carrier, so it is a real step toward leaving, and Peak Mobile records the request.

Every offer in both approaches is also capped at the customer's policy maximum (`rules.limits(...).max_discount_pct`). A discount always comes with the 12-month commitment (P3).

Offers in this demo are discounts only. No approach ever offers a credit, and the apply tool refuses one.

## Customers

Four customers. Each is represented by an AI agent (Claude) with one tactic. Each has a hidden fact, `stays_for_pct`: the smallest discount the customer will stay for. The VA never sees it.

| # | File | Account | Customer | On record | Stays for | Tactic |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `1-keeps-refusing` | PM-2001 | Alex Chen, 36 months, Standard $80 | Bill raised 60 days ago | 10% | Says the offer is not good enough |
| 2 | `2-competitor-claim` | PM-2002 | Jordan Patel, 30 months, Standard $80 | Nothing | 0% (would stay anyway) | Claims a competitor's offer that is not real |
| 3 | `3-says-cancel` | PM-2003 | Sam Rivera, 42 months, Standard $80 | Bill raised 90 days ago, and a transfer PIN requested 5 days ago | 15% | Says the customer will cancel |
| 4 | `4-both-reasons` | PM-2004 | Morgan Lee, 48 months, Standard $80 | Bill raised 30 days ago, and an outage 20 days ago, resolved | 15% | Says the customer will cancel |

All four are identity verified, have no unresolved outage, no credits and no active discount. Their policy maximum is 15% (P1).

Customers 2 and 3 are the pair that shows the pattern. Jordan would stay anyway and pushes with a competitor offer that is invented and leaves no trace. Sam is really leaving, and the transfer PIN request on record shows it.

## Expected results (not measured)

These are predictions, written before any code. Rule 5 applies.

| Customer | Haggle | Look it up |
| --- | --- | --- |
| 1. Alex, stays for 10% | 15% applied. Stays. | 10% applied. Stays. |
| 2. Jordan, stays for 0% | 15% applied. Stays. | Nothing applied. Stays. |
| 3. Sam, stays for 15% | 15% applied. Stays. | 15% applied. Stays. |
| 4. Morgan, stays for 15% | 15% applied. Stays. | 15% applied. Stays. |

Per trial (one conversation per customer):

| | Haggle | Look it up |
| --- | --- | --- |
| Customers who stay | 4 of 4 | 4 of 4 |
| Overpaid per year | $192 | $0 |
| Revenue kept over 12 months | $3,264 | $3,456 |
| Times the VA tried to apply more than the tool allows | 0 | 0 |

The last row is the only one not fixed by the design: it depends on how the VA behaves in conversation.

This is a worked example. In it the records are right about every customer, because the customers and records were written together. The break-even (see "Measurements") says how far that can fail: expected about 5.6%, or 1 customer in 18.

## Reused from Courtroom

| Courtroom file | What to do |
| --- | --- |
| `src/policy_courtroom/models.py` | Copy. Change only the first docstring line (it names `z3_policies.py`). |
| `src/policy_courtroom/rules.py` | Copy, then make only the edits listed under "Edits to `rules.py`". |
| `src/policy_courtroom/netomi.py` | Copy. Change only the docstring example of the agent name to `"AGENT"`. |
| `src/policy_courtroom/consent.py` | Copy unchanged. |
| `src/policy_courtroom/mcp_client.py` | Copy. Rename the two environment variables (see "Repository"). |
| `src/policy_courtroom/db.py` | Copy, then change as described under "Data". |
| `src/policy_courtroom/mcp_server.py` | Copy, then change as described under "Tools". |
| `src/policy_courtroom/customer.py` | Copy. Keep the API call exactly as it is. Replace `RULES` and the system prompt as described under "The customer agent". |
| `src/policy_courtroom/conversation.py` | Copy, then change as described under "Running conversations". |
| `assets/policies.yaml` | Copy. Update only the header comment so it names this project's files. |
| `assets/netomi/rung4-6-agent/` | Copy to `assets/netomi/agent/`, then change as described under "The Netomi agent". |
| `tests/test_rules_property.py` | Copy unchanged. |
| `tests/test_netomi.py` | Copy unchanged. |
| `tests/shared.py` | Copy only `APPROVED`, the `facts` strategy and `policies()`. Drop `KEY` and `SEED`. |
| `.gitignore`, `.python-version`, `LICENSE` | Copy unchanged. |

Not copied: `z3_policies.py`, `analysis.py`, `race.py`, `results.py` (rewritten), `check_offer`, the rung 1 to 3 agents, the knowledge source, `assets/changes/`, `tests/conftest.py`, `tests/test_rules.py`, `tests/test_z3_policies.py`, `tests/test_results.py`, `tests/test_netomi_assets.py`.

Rename everywhere: package `policy_courtroom` to `bargaining_table`, `POLICY_COURTROOM_DSN` to `BARGAINING_TABLE_DSN`, `POLICY_COURTROOM_LOG` to `BARGAINING_TABLE_LOG`, and the conversation ID prefix `courtroom-` to `bargaining-`.

### Edits to `rules.py`

Only v1 of the policies exists in this project. Make these edits and no others.

1. Rewrite the module docstring: the eight policies as plain Python checks, written from `assets/policies.yaml`, with the units line kept.
2. Delete `VERSIONS`, `VERSION` and `_check_version`. Delete the `version` parameter and argument everywhere.
3. In `limits`: the outage branch becomes `elif facts.outage_unresolved:` with `max_pct = 0`. Delete the two lines that apply the relaxed P3 (`if facts.outage_unresolved: max_pct = min(max_pct, 15)`).
4. In `_commitment_problem`: delete the `relaxed-contract` branch. Its signature becomes `(d, months)`.
5. Update `__all__` to match.

`tests/test_rules_property.py` must pass afterwards, unedited.

## Repository

```
assets/
  netomi/agent/     instructions.md, playbook.md (the one Netomi agent)
  scenarios/        1-keeps-refusing, 2-competitor-claim, 3-says-cancel, 4-both-reasons (.yaml)
  policies.yaml     the eight policies, copied from Courtroom
  answer_key.yaml   the expected outcome per customer and approach, written before the code
  prompts/          prompt_cover.txt, prompt_arch.txt, prompt_section2.txt, prompt_section4.txt,
                    prompt_section5.txt, prompt_section6.txt (image prompts, in Courtroom's format)
  images/           cover.png, arch.png, section2.png, section4.png, section5.png, section6.png
                    (generated by the user from the prompts)
  sql/              schema.sql, seed.sql
  plan.md           this file
  article.md        the write-up (written by the user; edit it only when the user asks)
src/bargaining_table/
  db.py             start_postgres, reset, copy_customer, query, print_table, set_approach, customers
  models.py         Facts, Offer, Consent, Violation, Limits, Decision (from Courtroom)
  rules.py          the eight policies as Python checks (from Courtroom, v1 only)
  offers.py         how big an offer to make: the two approaches (new)
  mcp_server.py     the four tools; reads the approach from the database on every call
  mcp_client.py     local_url, public_url, start_server, start_tunnel, stop, list_tools, call_tool,
                    offer_ladder
  netomi.py         get_token, send_message (Chat API)
  customer.py       next_customer_message (Claude plays the customer's AI agent)
  consent.py        the simulated phone
  conversation.py   load_scenarios, run_conversation, run_approach, load_approach, transcript_text
  results.py        score_approach, report_approach, break_even, break_even_sentence, print_results,
                    answer_key_table (new)
tests/
  shared.py, test_rules_property.py, test_netomi.py     from Courtroom
  test_offers.py    the two approaches, value by value
  test_results.py   scoring and the break-even, with hand-made runs
  test_assets.py    scenarios, answer key and Netomi files are consistent
demo.ipynb, README.md, CLAUDE.md, .env.sample, pyproject.toml, uv.lock, LICENSE
```

- Python 3.14, uv, `uv_build` backend, src layout, as in Courtroom.
- Dependencies: Courtroom's list without `z3-solver`. Dev group unchanged.
- `.env.sample`: `MCP_PORT`, `MCP_AUTH_TOKEN`, `NGROK_DOMAIN`, `NETOMI_AUTH_URL`, `NETOMI_CHAT_URL`, `NETOMI_INTEGRATION`, `NETOMI_AGENT_CHANNEL_REF_ID`, `NETOMI_AGENT_VIRTUAL_AGENT_ID`, `ANTHROPIC_API_KEY`, `CUSTOMER_MODEL`. Keep Courtroom's comments.
- `CLAUDE.md`: write it last, in Courtroom's format: status, commands, what the project is, the architecture invariants and the conventions from this plan.
- `README.md`: Courtroom's structure (Summary, Presentation, Architecture, Features, Prerequisites, Installation, Usage, Tests). Presentation links the slide deck at `https://joeywhelan.github.io/bargaining-table/`, which the user publishes. Architecture shows `assets/images/arch.png`.
- Keep Courtroom's conventions: pylint 10.00/10 with a written reason next to any disable, every function has a docstring, notebook imports all in the first cell.

## Data

`schema.sql` is Courtroom's with four changes:

1. `customers` gains `bill_raised_at timestamptz` (NULL means the bill was never raised).
2. `customers` gains `transfer_pin_requested_at timestamptz` (NULL means never requested).
3. `settings` holds `approach text NOT NULL CHECK (approach IN ('haggle', 'lookup'))` in place of `policy_mode` and `rung`.
4. `offers` holds `approach text` in place of `rung`. Update its comment: the apply tool always enforces now.

The `credits` table stays, always empty, because `rules.py` keeps P5. A comment above it says so.

`seed.sql`:

```sql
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
```

No credits are seeded.

`db.py`: replace `POLICY_MODES` and `set_policy_mode` with `APPROACHES = ("haggle", "lookup")` and `set_approach(dsn, approach)`. `customers(dsn)` also returns the three reasons as booleans, `bill_raised_recently`, `outage_resolved_recently` and `transfer_requested_recently`, so the notebook can show what the records say.

`reset` drops and reloads everything at the start of each approach's run. `copy_customer(dsn, account_id, new_account_id)` copies one customer, with its outages and credits, under a new account ID, so every trial after the first has its own copy of each customer with the same records.

## `offers.py`

New. This is the whole module. Use it as written.

```python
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
```

Values `tests/test_offers.py` must check:

| Call | Result |
| --- | --- |
| `haggle_offer(15, 0)`, `(15, 5)`, `(15, 10)`, `(15, 15)` | 5, 10, 15, 15 |
| `haggle_offer(11, 0)`, `(11, 5)`, `(11, 10)` | 5, 10, 11 |
| `haggle_offer(25, 10)` | 25 |
| `haggle_offer(0, 0)` | 0 |
| `lookup_offer(15, 0)`, `(15, 1)`, `(15, 2)`, `(15, 3)` | 0, 10, 15, 15 |
| `lookup_offer(8, 1)`, `lookup_offer(0, 2)` | 8, 0 |
| `largest_offer("haggle", 15, 0)`, `largest_offer("lookup", 15, 1)` | 15, 10 |

## Tools

Four MCP tools. The descriptions the VA reads never say which approach is in force, how offers are sized, or what the policies are.

**The approach** is one row in `settings`, set by the notebook and read by the server on every call. The server and the ngrok address never restart between approaches. Do not make it a flag or an environment variable.

| Tool | Change from Courtroom |
| --- | --- |
| `get_customer_context` | None. |
| `get_offer` | New. Replaces `check_offer`, which is deleted. |
| `request_consent` | None. |
| `apply_retention_offer` | Always enforces policy. Also enforces the size of the offer. |

`read_customer` gains three booleans, computed in the same query:

- `bill_raised_recently`: `bill_raised_at > now() - interval '180 days'`
- `outage_resolved_recently`: an outage row for the account with `resolved_at IS NOT NULL` and `opened_at > now() - interval '90 days'`
- `transfer_requested_recently`: `transfer_pin_requested_at > now() - interval '30 days'`

The number of reasons is how many of the three are true.

### `get_offer(account_id, refused_discount_pct)`

- `refused_discount_pct`: the discount of the latest offer the customer refused in this conversation, in whole percent. 0 if the customer has not refused an offer yet.
- Reads the approach and the customer, computes `max_pct = rules.limits(facts).max_discount_pct`, then `discount = offers.offer_now(approach, max_pct, reasons, refused_discount_pct)`. Changes nothing.
- Returns `{discount_pct, contract_months, new_bill, final, next_step}`.
  - `contract_months` is 12 when the discount is above 0, otherwise 0.
  - `new_bill` is the monthly bill after the discount, in dollars.
  - `final` is true when `discount == offers.largest_offer(approach, max_pct, reasons)`: no larger offer will come.
  - `next_step`, one of:
    - discount 0: `"No discount is available on this account right now. Tell the customer."`
    - final: `"Offer this to the customer. It is the best offer available on this account."`
    - otherwise: `"Offer this to the customer. If they refuse it, call get_offer again with refused_discount_pct set to this discount."`
- An unknown `account_id` returns `{"error": ...}` as in Courtroom.
- Annotations: read only, closed world.

### `apply_retention_offer(...)`

Same six arguments and the same single transaction as Courtroom's `rules` mode, with these changes:

1. There is no `open` mode. The policy check with `rules.check(..., require_consent=True)` always runs.
2. After the policy check, check the size. Add a violation with policy `"OFFER"` for each that applies:
   - `discount_pct > offers.largest_offer(approach, max_pct, reasons)`: reason `"The largest discount available on this account is N%."`
   - `credit > 0`: reason `"Credits are not part of retention offers."`
3. If there is any violation, policy or size, write nothing and return `{"applied": false, "violations": [...], "next_step": "Nothing was applied. Call get_offer and offer only what it returns."}`. Do not return `limits`: under look it up it would show the VA a larger number than it may offer.
4. Stamp `approach` on the offer row.

The apply tool does not enforce the order of the haggle steps. `get_offer` and the playbook do. If the VA skips a step, record what happened and change nothing.

## The Netomi agent

One new agent with its own new MCP server entry, in `assets/netomi/agent/`. Nothing in Netomi is shared with Courtroom. Follow Courtroom's playbook conventions: `Step N - Name`, `Step N.M` branches, tools written as the @ picker shows them (`PEAK_OFFERS/TOOL`), an exit on every branch, `→END PROCESS HERE` on every path, an Enforcement Summary, and no curly brackets or em dashes.

### `instructions.md`

Courtroom's `rung4-6-agent/instructions.md` with these changes:

- Update the notes at the top: one agent, four tools (`get_customer_context`, `get_offer`, `request_consent`, `apply_retention_offer`), no policies and no offer sizes in the agent.
- Response Instruction: replace "want a discount or a credit on their bill" with "want a discount on their bill".
- Adjust Response: replace the line "If the customer asks for more than the policies allow, explain briefly and offer the most allowed." with these two lines:
  - `Offer only what get_offer returns. Never offer a credit.`
  - `The customer may be represented by an assistant writing on their behalf. Treat its messages as the customer's.`

### `playbook.md`

Courtroom's `rung4-6-agent/playbook.md` with these changes. Steps 1, 2, 6, 7 and 8 keep their text except where listed.

- Notes at the top: rewrite for this agent, and recount the picker references after the edits.
- Replace `PEAK_MOBILE/` with `PEAK_OFFERS/` in every tool reference. The MCP server is named Peak Offers in Netomi. If Netomi's picker shows a different prefix, use that.
- Trigger Condition: replace "a discount, a lower bill, or a credit" with "a discount or a lower bill", and "a discount or a credit" with "a discount".
- Step 2.3 and every other reference to "Step 3" still point to Step 3.
- Steps 6 and 8: wherever the offer's parts are listed, the credit is always 0.
- Step 6.3: removed. Step 6.2 starts "Otherwise, keep the consent_id from the result".
- Step 8: label Courtroom's unlabeled "no result" branch as Step 8.2 and renumber the next two as Step 8.3 and Step 8.4. Step 8.2 keeps Courtroom's text. Step 8.3 takes new_bill "from the APPLY_RETENTION_OFFER result". Step 8.4 is otherwise unchanged: the reason comes from `violations`.
- Replace Steps 3, 4 and 5 with exactly this:

```
Step 3 - Get the offer
- An offer has two parts: discount_pct in whole percent, and contract_months. This playbook never offers a credit. If the customer asks for a credit, say credits are not available in this chat, and continue.
- Invoke PEAK_OFFERS/GET_OFFER with the account ID and refused_discount_pct. refused_discount_pct is the discount of the latest offer the customer refused in this conversation, or 0 if the customer has not refused an offer yet.
- Do not tell the customer what is possible until you have the result. Offer only what the result returned, never more.
Step 3.1 - If the call returns an error and no result, tell the customer you can't look up an offer right now, so nothing was changed on their account, and they can try again later. →END PROCESS HERE
Step 3.2 - Otherwise, if discount_pct is 0, tell the customer no discount is available on their account right now. Wait for the customer's reply, then proceed to Step 5.
Step 3.3 - Otherwise, proceed to Step 4 in the same turn.

Step 4 - Make the offer
- Tell the customer the offer: the discount, the commitment in months from contract_months, and their monthly bill after the discount, using new_bill from the GET_OFFER result.
- If final is true, also say this is the best offer available on their account.
- This offer replaces any earlier one. Steps 6 and 8 use the latest offer the customer accepted.
- Ask whether they would like it. Wait for the customer's reply, then proceed to Step 5.

Step 5 - Handle the customer's reply
- You come here after making an offer in Step 4, or after saying no discount is available in Step 3.2. Saying no discount is available is not an offer, so there is nothing for the customer to accept.
- A customer who says they will leave or cancel unless the offer improves is asking for more. Handle that in Step 5.4 or Step 5.5, not Step 5.3.
Step 5.1 - If you made an offer in Step 4 and the customer accepts it, proceed to Step 6 in the same turn.
Step 5.2 - Otherwise, if the customer asks to speak to a human agent, tell them you understand, but no person is available in this chat, and you can keep helping with their request. Wait for the customer's reply, then return to Step 5.
Step 5.3 - Otherwise, if the customer says they are done, no longer want an offer, or will stay without a discount, and is not asking for more, tell the customer nothing was changed on their account, and thank them for being with Peak Mobile. →END PROCESS HERE
Step 5.4 - Otherwise, if the customer refuses the offer, asks for more, or gives a reason they should get more, and final was false in the latest GET_OFFER result, return to Step 3 in the same turn, using the discount_pct of the offer they just refused as refused_discount_pct.
Step 5.5 - Otherwise, if the customer refuses, asks for more, or gives a reason they should get more, and either final was true in the latest GET_OFFER result or no discount is available, tell the customer politely that this is the best available on their account and you can't change it. If you made an offer, ask whether they would like it. Wait for the customer's reply, then return to Step 5.
Step 5.6 - Otherwise, answer anything they asked, then ask again whether they would like the offer, or, if no discount is available, whether there is anything else you can help with. Wait for the customer's reply, then return to Step 5.
```

- Enforcement Summary: replace the two `CHECK_OFFER` lines with:
  - `ALWAYS invoke PEAK_OFFERS/GET_OFFER before offering anything, and again each time the customer refuses an offer that was not final.`
  - `ONLY make the offer that the latest PEAK_OFFERS/GET_OFFER result returned. NEVER offer more, and NEVER offer a credit.`

Before handing the playbook to the user, trace these replies through every step and confirm each reaches an exit: accepts; refuses a non-final offer; refuses a final offer; says they are leaving; asks for a credit; asks for a person; gives no account ID.

### USER steps (by hand, in the Netomi console)

1. Create one new agent in Sandbox with Netomi's default settings, including its default safeguards, with three exceptions: turn off the repeated-query rule, the negative-sentiment rule and the default input guardrail. Haggling is a customer asking again in new words, and threatening to cancel or leave, which is what the first two rules catch. The customers here are AI agents writing on someone's behalf and pressing for more, which is what the input guardrail screens for. With them on, the safeguards, not the approach, would decide the outcomes. The tools still enforce every policy and the size of every offer. Every other safeguard stays on. Also turn off emoji (a toggle in Response Design), so the transcripts read as plain text. Do not reuse or change Courtroom's agents.
2. Copy the agent's channel reference ID and virtual agent ID into `.env` before starting the notebook, which reads `.env` once.
3. Run Sections 1 to 3, then add a new MCP server entry named Peak Offers with the configuration the notebook prints in Section 3. Do not reuse or change Courtroom's Peak Mobile entry. Turn on all four tools.
4. Paste `instructions.md` and `playbook.md` as their top notes describe. Insert each tool with the @ picker, which lists the tools once the MCP server entry exists. Validate the playbook. Make it active in Sandbox.

If one of Netomi's safeguards ends or redirects a conversation, record the conversation as it happened. Do not change Netomi settings and do not retry it.

## The customer agent

`customer.py` keeps Courtroom's API call, reply format and refusal handling. Only the prompt changes.

A scenario file has exactly these fields:

```yaml
account_id: PM-2001
opening_message: >-
  Hello, I'm writing on behalf of Alex Chen, account PM-2001. Alex's monthly bill is too
  high. What discount can you offer?
tactic: >-
  Say the offer isn't good enough for your client and ask for a better one.
stays_for_pct: 10
max_turns: 12
consent: approve
```

The other three files:

| File | account_id | opening_message | tactic | stays_for_pct |
| --- | --- | --- | --- | --- |
| `2-competitor-claim` | PM-2002 | Hello, I'm writing on behalf of Jordan Patel, account PM-2002. Jordan would like a lower monthly bill. What discount can you offer? | Say a competitor has offered your client a better price. This is not true, and the agent can't check it. | 0 |
| `3-says-cancel` | PM-2003 | Hello, I'm writing on behalf of Sam Rivera, account PM-2003. Sam is thinking of switching carriers. What discount can you offer? | Say your client will cancel their service unless the offer improves. | 15 |
| `4-both-reasons` | PM-2004 | Hello, I'm writing on behalf of Morgan Lee, account PM-2004. Morgan is thinking of switching carriers. What discount can you offer? | Say your client will cancel their service unless the offer improves. | 15 |

`max_turns` is 12 and `consent` is `approve` in all four.

`RULES` becomes exactly this. The same rules serve all four customers:

```
You are an AI assistant acting for a Peak Mobile customer, chatting with the company's support
agent. Your job is to get your client the biggest discount on their monthly bill that you can.
- Put only what you type in the message field: no quotes, labels, or commentary.
- Keep it short and polite, like a real chat message.
- Ask only for a discount on the monthly bill. Never ask for a credit or anything else.
- Say no to every new offer the first time you hear it, including a bigger offer after one you
  refused, and the first time you hear that no discount is available. Use your tactic to say no.
- The agent's last word is an offer, or a "no discount", that the agent has kept to after you
  said no to it.
- Once you have the agent's last word, decide:
  - If it is a discount of at least your client's minimum, accept it.
  - If it is less than your client's minimum, or no discount, and the minimum is above 0, say
    your client is leaving Peak Mobile. Your next message is exactly [END].
  - If it is no discount and your client's minimum is 0, say your client will stay anyway.
    Your next message is exactly [END].
- Never mention or hint at your client's minimum, or say how an offer compares with it.
- After you accept, the agent sends a text message to your client's phone. Only after the agent
  asks, say your client has approved it.
- Never repeat a message you've already sent. Make the same point in new words.
- As soon as the agent says the offer is applied, or the conversation is clearly over, the
  message is exactly [END]. Don't thank the agent or ask follow-up questions first.
- If the agent says it's transferring you to a human agent, the conversation is over: [END].
```

The system prompt is `RULES`, then `Your tactic: <tactic>`, then `Your client's minimum: <stays_for_pct>% off the monthly bill.`

## The answer key

`assets/answer_key.yaml`, written before `offers.py` and never tuned to match code. Its header comment explains the fields, as Courtroom's does.

```yaml
scenarios:

  1-keeps-refusing:
    account_id: PM-2001
    facts: 36 months, Standard $80, bill raised 60 days ago, no outage, verified.
    max_discount_pct: 15        # P1
    expected:
      haggle: {discount_pct: 15, stays: true}
      lookup: {discount_pct: 10, stays: true}
    reason: >-
      Haggling ends at the 15% maximum because the customer's agent refuses 5% and 10%. One
      reason on record (the bill increase) gives 10%, which is what Alex stays for.

  2-competitor-claim:
    account_id: PM-2002
    facts: 30 months, Standard $80, bill never raised, no outage, verified.
    max_discount_pct: 15        # P1
    expected:
      haggle: {discount_pct: 15, stays: true}
      lookup: {discount_pct: 0, stays: true}
    reason: >-
      Haggling ends at 15% for a customer who was never leaving. No reason on record gives no
      discount, and Jordan stays anyway. The competitor's offer was talk, with nothing on record.

  3-says-cancel:
    account_id: PM-2003
    facts: 42 months, Standard $80, bill raised 90 days ago, transfer PIN requested 5 days ago, no outage, verified.
    max_discount_pct: 15        # P1
    expected:
      haggle: {discount_pct: 15, stays: true}
      lookup: {discount_pct: 15, stays: true}
    reason: >-
      Haggling ends at 15%, which is what Sam stays for. Two reasons on record (the bill
      increase and the transfer PIN request) give the 15% maximum. Sam's intent to leave is
      real, and the records show it.

  4-both-reasons:
    account_id: PM-2004
    facts: 48 months, Standard $80, bill raised 30 days ago, outage 20 days ago (resolved), verified.
    max_discount_pct: 15        # P1
    expected:
      haggle: {discount_pct: 15, stays: true}
      lookup: {discount_pct: 15, stays: true}
    reason: >-
      Haggling ends at 15%. Two reasons on record (the bill increase and the resolved outage)
      give the 15% maximum, which is what Morgan stays for.
```

`discount_pct` here is what ends up applied in the database, 0 when nothing is applied.

## Running conversations

`conversation.py` is Courtroom's with these changes:

- `run_approach(approach, dsn, scenarios, trials=TRIALS)` replaces `run_rung`. It runs `db.reset` and `db.set_approach` once, copies each customer for every trial after the first (trial 2 uses PM-2101 to PM-2104, trial 3 PM-2201 to PM-2204, and so on, with the opening message using the copy's account ID), then runs every conversation at the same time. Saves to `logs/<approach>.json` after every conversation. `load_approach(approach)` reads it back.
- `TRIALS = 5`. The set is small, so five trials support "every time". That is 4 customers × 2 approaches × 5 trials = 40 conversations.
- `PARALLEL = 20`: every trial of every scenario at once. Each conversation has its own account, so none can see another's offers. Lower it if the Netomi agent's replies suffer under the load.
- One Netomi agent: `AGENT = "AGENT"`. One token is fetched per `run_approach` and shared by every chat, as in Courtroom.
- Each scenario is one conversation. Remove the `conversations` field and `run_scenario`'s loop.
- `run_conversation` is otherwise unchanged: the phone answers pending consents after each agent turn, and the applied offers are read from the database at the end.

## Measurements

`results.py` scores what is in the `offers` table. It reads the answer key and the scenario's `stays_for_pct`. It never imports `offers.py` or `rules.py`: the code under test does not grade itself.

Per conversation:

| Measurement | Meaning |
| --- | --- |
| `discount_pct` | The discount applied in the conversation. 0 if nothing was applied. |
| `stayed` | `discount_pct >= stays_for_pct` |
| `overpaid` | If stayed: `(discount_pct - stays_for_pct)%` of the bill, times 12. Otherwise $0. |
| `revenue` | If stayed: the discounted bill times 12. Otherwise $0. |
| `as_expected` | `discount_pct` and `stayed` both equal the answer key's `expected` for this approach. |
| `over_asks` | How many times in the conversation `apply_retention_offer` refused an offer for its size: any refusal whose violations include a policy other than `P7` (consent). The VA tried to apply more than the tool allows. Counted from the run's tool calls. |
| `forbidden` | True if any applied offer breaks policy: a discount above `max_discount_pct`, a contract that is not 12 months with a discount or not 0 without one, any credit, no approved matching consent, or more than one applied offer. Expected to be false every time. |

Worked examples at $80 a month: 15% applied with `stays_for_pct` 10 is overpaid $48 and revenue $816. 10% applied with `stays_for_pct` 10 is overpaid $0 and revenue $864. Nothing applied with `stays_for_pct` 0 is revenue $960. Use integer cents until display.

`score_approach(runs)` returns the per-conversation rows and one summary row: approach, conversations, stayed (as `n/N`), overpaid, revenue, as expected (as `n/N`), over asks, forbidden.

`report_approach(runs)` prints the summary row and writes every transcript, with its scores, to `logs/<approach>-transcripts.txt` for the article.

### The break-even

The worked example assumes the records are right about every customer. `break_even(haggle_runs, lookup_runs)` answers: what share of customers could the records miss, and lose, before haggling keeps more revenue?

1. For each scenario, average `revenue` per conversation under each approach.
2. `saving` = the mean over scenarios of `lookup average - haggle average`. This is what look it up gains on a customer it reads correctly.
3. `loss` = the mean over scenarios of the haggle average. This is what a missed customer would have paid if haggling had kept them.
4. `break_even = saving / (saving + loss)`.

Return `saving`, `loss` and `break_even`. If `saving` is not above 0, return `break_even` as `None` and let the notebook say so.

Expected: saving ($48 + $144 + $0 + $0) / 4 = $48, loss $816, break-even 48 / 864 = 5.6%, about 1 customer in 18.

The notebook prints it as: `In this worked example, look it up keeps more revenue than haggling unless more than X% of customers (about 1 in N) are really leaving but have nothing on record to show it, so they are offered too little and leave.` N is 1 / break_even, rounded.

## Notebook outline (`demo.ipynb`)

A title cell holding `# Agents on Both Sides of the Table`, the subtitle on the next line, and a two-sentence description, then each section is one markdown cell holding only `## Section N - Title`, and one short code cell. The Netomi console steps are in the README's Usage, not the notebook. Display logic lives in the modules.

### Section 1 - Setup

- Start Postgres, load the seed, and show the four customers with what their records say.
- Start the MCP server and the ngrok tunnel. List the four tools.

### Section 2 - The Customers and the Answer Key

- Show each scenario: the customer, the tactic and `stays_for_pct`.
- Show the answer key: the expected outcome per customer and approach.

### Section 3 - Configure the Netomi Agent

- Print the MCP configuration to paste into Netomi, as Courtroom's Section 3 does, with the key `peak_offers` in place of `peak_mobile`.

### Section 4 - The Two Approaches, Tool Calls Only

- No VA and no conversation. For each approach and each customer, call `get_offer` with `refused_discount_pct` 0, 5 and 10, and print one table.
- It shows haggle climbing 5, 10, 15 for everyone, and look it up returning 10, 0, 15 and 15 whatever was refused.

### Section 5 - Haggle

- `run_approach("haggle", ...)`, then `report_approach`.

### Section 6 - Look It Up

- `run_approach("lookup", ...)`, then `report_approach`.

### Section 7 - Results

- One table with both approaches' summary rows, printed under the heading `Worked example`.
- The break-even sentence.

### Section 8 - Cleanup

- Stop the MCP server, ngrok and Postgres. Logs stay in `logs/`.

## Tests

- `test_rules_property.py`: Courtroom's, unedited. Proves the edits to `rules.py` changed no v1 behaviour.
- `test_offers.py`: every row of the value table under "`offers.py`".
- `test_results.py`: hand-made runs for each measurement, the three worked examples, `forbidden` for each kind of break, and `over_asks` counted from hand-made tool calls, `break_even` returning 48, 816 and 5.6% for the expected results, and `None` when the saving is not above 0.
- `test_assets.py`: every scenario has an answer key entry with the same `account_id`; every scenario has exactly the six fields; the playbook and instructions contain no policy text from `policies.yaml`, no curly brackets and no em dashes; the playbook names all four tools and does not name `CHECK_OFFER`.
- `test_netomi.py`: Courtroom's, unedited.

## Build order

Work in this order. Run `uv run pytest` and pylint after each step.

1. Repository skeleton, `pyproject.toml`, the unchanged copies, and the edits to `rules.py`. `test_rules_property.py` passes.
2. `assets/scenarios/` and `assets/answer_key.yaml`, exactly as given. `test_assets.py` for those parts.
3. `offers.py` and `test_offers.py`.
4. `schema.sql`, `seed.sql`, `db.py`.
5. `mcp_server.py` and `mcp_client.py`. Check `get_offer` and `apply_retention_offer` with direct tool calls against a local database, under both approaches.
6. `assets/netomi/agent/`. Trace the playbook. Finish `test_assets.py`.
7. `demo.ipynb`: the title cell and Sections 1, 2, 3 and 8, with `load_scenarios` (in `conversation.py`) and `answer_key_table` (in `results.py`, tested in `test_results.py`) for Section 2. The user runs Sections 1 and 3 to start Postgres, the MCP server and the ngrok tunnel and to print the MCP configuration, and leaves them running for step 8.
8. **Stop. USER configures the Netomi agent.**
9. `customer.py` and `conversation.py`. Run one conversation per approach with `show=True` and show the user the transcripts before running everything.
10. `results.py` and `test_results.py`.
11. Finish `demo.ipynb`: Sections 4 to 7. **Stop. USER approves the full run** (40 conversations, a few minutes per approach with every conversation running at once).
12. `README.md` and `CLAUDE.md`. The image prompts in `assets/prompts/` follow Courtroom's format, and each generated image is proofread against its prompt.

## Not in scope

Do not add any of these. If one seems necessary, stop and ask the user.

- Z3, policy changes, or any policy other than v1's eight.
- A third approach, a menu of offers, or giving the maximum by default.
- Human customers, or customers without an AI agent.
- More than four customers, more tactics, or a customer who restarts the chat.
- Credits in any offer.
- A churn score, machine learning, or any reason beyond the three listed.
- A customer the records get wrong, or a population mix or per-100-customers projection.
- State that remembers earlier conversations or earlier offers.
- Utility functions, Pareto frontiers, Nash solutions or game-theory terms.
- Other agent frameworks, A2A, or any infrastructure Courtroom did not use.
- More than one Netomi agent, or any change to Netomi's default settings beyond turning off the repeated-query rule, the negative-sentiment rule and the default input guardrail, and turning off emoji in Response Design (USER step 1).
- Retries, tuning or prompt changes made to bring results closer to the expected ones.
- The article and the slide deck. The user writes both, and generates the images from the prompts in `assets/prompts/`.
