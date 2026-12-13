# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status

Built through step 12 of `assets/plan.md`'s "Build order". The article's results come from a full run from scratch on 2026-12-13, in which all 40 conversations matched the answer key. `assets/article.md` gives them in its Haggle, Look It Up and Results sections: the two summary rows and the break-even sentence. The user writes `assets/article.md` ("Agents on Both Sides of the Table") and the slide deck: create or edit them only when the user asks. The article's images (`cover`, `arch`, `section2`, `section4`, `section5`, `section6`) are generated and in `assets/images/`; the section images show the design and the answer key, never run results. The repo and package keep the name `bargaining-table` / `bargaining_table`. The design is in `assets/plan.md`, whose "Read this first" rules override everything else, including this file. Keep this file and the plan consistent when either changes. Section 1 empties `logs/`, so rerunning it replaces the full run's logs. The logs aren't kept. If a rerun's numbers differ from the article's, tell the user.

Most code is copied from Courtroom (github.com/joeywhelan/policy-courtroom, cloned at `../policy-courtroom`). The plan's "Reused from Courtroom" table says which files were copied and what changed.

## Commands

Python 3.14, managed with uv (`uv_build` backend, src layout).

```bash
uv sync                                        # install deps, including the dev group
uv run pytest                                  # all tests
uv run pytest tests/test_offers.py::test_name  # one test
uv add <pkg>  /  uv add --dev <pkg>            # add a dependency (keeps uv.lock in sync)
uv run --with pylint pylint src/bargaining_table tests   # lint (pylint isn't a project dependency)
BARGAINING_TABLE_DSN=postgresql://... uv run python -m bargaining_table.mcp_server
                                               # MCP server alone (the notebook starts it via mcp_client.start_server)
```

Docker must be running: Postgres is started through testcontainers, not a local install. Every conversation also needs the ngrok tunnel so Netomi can reach the MCP server, and `.env` (copy `.env.sample`) holds `MCP_PORT`, `MCP_AUTH_TOKEN` (the bearer token every MCP request must carry), `NGROK_DOMAIN` (a fixed domain, so Netomi's MCP config never changes), the Netomi Chat API credentials (`NETOMI_AUTH_URL`, `NETOMI_CHAT_URL`, `NETOMI_INTEGRATION`), the one agent's `NETOMI_AGENT_CHANNEL_REF_ID` / `NETOMI_AGENT_VIRTUAL_AGENT_ID`, and `ANTHROPIC_API_KEY` / `CUSTOMER_MODEL` for the simulated customer agents. The modules call `load_dotenv()` when imported, so the notebook reads `.env` once, in Section 1: a change to `.env` after that needs a kernel restart.

## What the project is

A demo notebook that runs four Claude-simulated customer AI agents against one Netomi agent for Peak Mobile, a fictional telecom, under two approaches, `haggle` and `lookup` ("look it up" in prose), and scores what landed in the `offers` table against `assets/answer_key.yaml`. The idea it demonstrates: **talk never moves the offer, only facts the company can check do.** This is a design pattern with a worked example, not an experiment: label revenue figures as a worked example, never as a finding.

- Haggle: offer 5%, then 10%, then the customer's policy maximum, one step per refusal.
- Look it up: count the reasons on the customer's record (none: no discount; one: 10%; two or more: the policy maximum). Nothing said in the chat moves it.
- Each customer has one tactic and a hidden `stays_for_pct` the Netomi agent never sees. Customers 2 and 3 are the pair that shows the pattern: Jordan would stay anyway and pushes with an invented competitor offer, while Sam is really leaving and has a transfer PIN request on record.
- Section 7 prints the break-even: how many customers the records could miss before haggling keeps more revenue.

## Architecture invariants

These cut across several modules and are easy to break:

- **The approach lives in the database** (`settings.approach`: `haggle` or `lookup`). The MCP server reads it on every call, so the server and the ngrok URL never restart between approaches. Don't make it a flag or an env var.
- **Two separate questions, two modules.** `rules.py` decides whether an offer is allowed (Courtroom's eight policies, v1 only). `offers.py` decides how big an offer is, and it is always capped at `rules.limits(facts).max_discount_pct`. `offers.py` is given verbatim in the plan.
- **`apply_retention_offer` always enforces** both the policies and the size limit (`offers.largest_offer`). It works in one transaction as in Courtroom, writes nothing on any violation, and never returns `limits` (under look it up it would show the Netomi agent a larger number than it may offer). It does not enforce the order of the haggle steps: `get_offer` and the playbook do.
- **Reasons come from the database, never the conversation:** a bill raised within 180 days, a resolved outage within 90 days, and a transfer PIN requested within 30 days. Customers' agents make claims on purpose.
- **Offers are discounts only.** No credits anywhere. A discount always comes with a 12-month contract.
- **`results.py` never imports `offers.py` or `rules.py`.** The code under test does not grade itself.
- **The answer key and scenarios are fixed.** Never edit them, or the prompts, to make results match. Report differences to the user.
- Tool descriptions the Netomi agent reads never reveal the approach, how offers are sized, or the policies.
- `run_approach` resets the database once, then gives each trial after the first its own copy of each customer (PM-21xx, PM-22xx, ...), so all 20 conversations run at once (`PARALLEL`) and none can see another's offers or consents. It fetches one Netomi token up front and passes it to every chat: fetching a new token invalidates the old one.

## Conventions

- **Simplicity and understandability override everything else.** Write explicit, boring code with one idea per function. Build only what the plan describes, and check its "Not in scope" list. If the plan is unclear, stop and ask.
- Where the plan gives exact text or code (`offers.py`, playbook steps, customer `RULES`, scenarios, answer key, seed), use it as written.
- **USER steps** (Netomi console configuration, approving a full 40-conversation run) are where you stop and wait.
- **Netomi files** (`assets/netomi/agent/`: `instructions.md`, `playbook.md`) use `Step N - Name` and `Step N.M` branches. Tools are written as the @ picker shows them (`PEAK_OFFERS/TOOL`). Every branch has an exit, every path ends in `→END PROCESS HERE`, and there is an Enforcement Summary. No curly brackets or em dashes. Trace every kind of customer reply through every step before handing a playbook over.
- **Netomi configuration** keeps the default settings, except the changes in the plan's USER step 1 (repeated-query rule, negative-sentiment rule and default input guardrail off; emoji off). Say nothing negative about Netomi in the notebook, README or comments: the user is a Netomi employee.
- **Images:** the prompts in `assets/prompts/` follow Courtroom's format (exact permitted strings, an arrow check where the diagram has many arrows, exclusions, sizes for GitHub and LinkedIn). The user generates the images into `assets/images/`. Proofread each against its prompt, then resize it to the prompt's exact canvas and compress it under its size limit (`magick ... -resize WxH! -colors 256`) in the scratchpad, and replace the original only when the user agrees.
- Pylint stays at 10.00/10 for `src/bargaining_table`, `tests` and the notebook, and every disable carries a written reason next to it. The IDE lints the notebook as one module, so all imports live in its first cell, with its one disable (`await-outside-async`). Every function has a docstring; `pyproject.toml` exempts `test_*` functions.
- Notebook sections are a markdown cell holding only `## Section N - Title`, then one short code cell. The Netomi console steps are in the README's Usage, not the notebook. Display logic lives in the modules (`db.print_table`, `mcp_client.offer_ladder`, `results.report_approach`, `results.answer_key_table`, `results.print_results`, `results.break_even_sentence`).
- **Tests:** `test_rules_property.py` and `test_netomi.py` are Courtroom's, unedited. `test_offers.py` checks every row of the plan's value table. `test_results.py` scores hand-made runs. `test_assets.py` checks that the scenarios, answer key and Netomi files are consistent. `tests/shared.py` holds `APPROVED`, the `facts` strategy and `policies()`.
- Renamed from Courtroom: `policy_courtroom` became `bargaining_table`, `POLICY_COURTROOM_*` became `BARGAINING_TABLE_*`, and the conversation ID prefix `courtroom-` became `bargaining-`.
