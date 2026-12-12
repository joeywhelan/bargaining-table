# Agents on Both Sides of the Table
## Contents
1.  [Summary](#summary)
2.  [Presentation](#presentation)
3.  [Architecture](#architecture)
4.  [Features](#features)
5.  [Prerequisites](#prerequisites)
6.  [Installation](#installation)
7.  [Usage](#usage)
8.  [Tests](#tests)

## Summary <a name="summary"></a>
A notebook that runs four customer AI agents against one Netomi agent for Peak Mobile, a fictional telecom, under two ways of deciding how big a retention discount to offer. Each customer is represented by an AI agent (Claude) with one tactic: refusing, claiming a competitor's offer, or threatening to cancel. The pattern it demonstrates: talk never moves the offer, only facts the company can check do. This is a design pattern with a worked example, not an experiment.

| Approach | How the offer is decided |
| --- | --- |
| Haggle | Offer 5%. If refused, 10%. If refused again, the customer's policy maximum. Then stop. |
| Look it up | Count the reasons on the customer's record: a bill raised within 180 days, a resolved outage within 90 days, a transfer PIN requested within 30 days. None: no discount. One: 10%. Two or more: the policy maximum. Nothing said in the chat moves it. |

Both approaches run on the same agent, playbook and tools; only one setting in the database changes. Policy is enforced in the apply tool throughout, as in [Reasoning in the Agent, Authority in the Tools](https://github.com/joeywhelan/policy-courtroom) (Policy Courtroom), which this project follows.

## Presentation <a name="presentation"></a>
[Slide deck](https://joeywhelan.github.io/bargaining-table/)

## Architecture <a name="architecture"></a>
![architecture](assets/images/arch.png)

- One Netomi agent resides in Netomi's cloud. Its instructions and playbook hold no policies and no offer sizes. It calls the tools on a local MCP server, reached through an ngrok tunnel with a bearer token.
- The MCP server (`mcp_server.py`) has four tools: `get_customer_context`, `get_offer`, `request_consent` and `apply_retention_offer`. Two modules answer two separate questions: `rules.py` decides whether an offer is allowed (the eight policies), and `offers.py` decides how big it may be. The approach (`haggle` or `lookup`) is stored in the database, and the server reads it on every call, so it never restarts between approaches.
- `get_offer` returns the offer to make now. `apply_retention_offer` always enforces both the policies and the size limit, in one transaction, and writes nothing on any violation.
- Postgres runs locally in Docker, through testcontainers. It holds the customers and their records (bill raises, outages, transfer PIN requests), the consents, every applied offer and the approach setting.
- The harness (`conversation.py`) relays each conversation between a customer's AI agent and the Netomi agent through the Netomi Chat API, every conversation at once. The customer's agent is simulated by Claude (`customer.py`, through the Anthropic API), playing one tactic from a scenario file. A simulated phone approves each consent request outside the chat.
- Every tool call is logged to `logs/`, and every conversation is scored (`results.py`) against an answer key written by hand before the code that sizes offers, never by the code under test.

## Features <a name="features"></a>
- Jupyter notebook, one section per step: setup, the customers and the answer key, the Netomi configuration, the two approaches as tool calls only, each approach, the results, and cleanup
- Four customers in `assets/scenarios/`, each with an AI agent, one tactic, and a hidden minimum discount it will stay for that the Netomi agent never sees
- The answer key (`assets/answer_key.yaml`), written before the code that sizes offers, and the eight policies (`assets/policies.yaml`, from Policy Courtroom)
- Netomi files in `assets/netomi/agent/`: instructions and one Text playbook, shared by both approaches
- The two approaches as tool calls only, with no agent: haggle climbing 5%, 10%, 15% for everyone, and look it up returning the same offer whatever was refused
- Five trials per customer per approach: 40 conversations, each trial on its own copy of the customer's records
- Measurements per approach: who stayed, money overpaid, revenue, matches with the answer key, over asks (how often the Netomi agent tried to apply more than the tool allows) and forbidden offers
- The break-even: how many customers the records could miss before haggling keeps more revenue, stated for the worked example

## Prerequisites <a name="prerequisites"></a>
- Python 3.14 and uv
- Docker, running
- ngrok account with a static domain
- Anthropic API key (the simulated customer agents)
- Netomi account: one AI agent with Chat API access

## Installation <a name="installation"></a>
- Copy `.env.sample` to `.env` and fill in the values
- `uv sync`
- `ngrok config add-authtoken <your token>`

## Usage <a name="usage"></a>
- In the Netomi console, create one agent in Sandbox with Netomi's default settings, except: turn off the repeated-query rule, the negative-sentiment rule and the default input guardrail, since the customer agents ask again and press for more by design, and turn off emoji in Response Design. Copy the agent's channel reference ID and virtual agent ID into `.env` before starting the notebook, which reads `.env` once
- Execute notebook Sections 1 to 3. Section 1 starts Postgres, the MCP server and the ngrok tunnel, and Section 3 prints the MCP server configuration for Netomi
- Finish the agent in the Netomi console:
  - Add an MCP server entry named Peak Offers with the configuration Section 3 printed, and turn on all four tools
  - Paste `assets/netomi/agent/instructions.md` and `playbook.md` as their top notes describe, insert each tool with the @ picker, validate the playbook and make it active in Sandbox
- Execute the remaining sections in order. Each approach takes a few minutes, with all 20 of its conversations running at once
- Each approach's runs are saved in `logs/` (gitignored) after every conversation, with every tool call the server received and a transcript file for each approach. Section 1 empties `logs/` at the start of each run, so copy anything you want to keep before running it again
- Section 8 stops the MCP server, ngrok and Postgres; the logs stay

## Tests <a name="tests"></a>
- `uv run pytest`: the policies, the two approaches value by value, scoring and the break-even, the Netomi client, and the consistency of the scenarios, answer key and Netomi files
