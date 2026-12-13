![Two robots at a card table: one pushes a tall stack of chips all in, while the other ignores the chips and studies the two cards face up on the felt](images/cover.png)

# Agents on Both Sides of the Table
*When a customer's AI agent negotiates with yours, let evidence set the offer, not pressure.*

---

## What This Article Covers

This article is a continuation of my previous article, [Policy Courtroom](https://www.linkedin.com/pulse/reasoning-agent-authority-tools-joey-whelan-nbinc/). In that article, I discussed different strategies for using a Netomi agent to enforce policy compliance. Its goal was to block non-compliant transactions.

This article pushes this to the next level: maximizing the profitability of transactions. Policy compliance is a given. The question here is how big a retention offer should be when the customer is represented by an AI agent of its own, one that will say whatever gets it a bigger discount.

I compare two approaches for negotiating with these customer agents. The first is a simple haggle: each time the customer's agent refuses, the discount goes up a step (5%, then 10%, then the policy maximum). The second is look it up: the discount depends only on facts the company can check on the customer's account, such as a recent bill increase, a recent outage, or a request for a number-transfer PIN. Nothing said in the chat moves it. The Netomi agent does the same thing under both approaches. It asks the offer tool what to offer and offers that. The approach lives in the company's systems, not in the model's judgment.

Four simulated customers, each with its own negotiating tactic, run against both approaches. The worked example shows where the revenue goes under each, and how many customers the account records could miss before haggling comes out ahead.

*Disclosure: I'm a Netomi employee.*

---

## Business Value

- **Customer agents are coming.** They'll say whatever works, and they never tire of asking.
- **Pressure shouldn't pay.** Under look it up, nothing said in the chat moves the offer.
- **Discounts go where they're needed.** Offers follow evidence on the account, not claims in the chat.
- **Every offer can be explained.** Each discount traces back to a fact in the company's records.
- **The policy lives in your systems, not the prompt.** The tools set the discount and reject anything over the limit.
- **The trade-off is measurable.** The break-even shows how many at-risk customers the records could miss before haggling wins.

---

## Architecture
![Architecture: the Netomi agent calls four MCP tools through an ngrok tunnel to an MCP server on the laptop, which sizes every offer from Postgres. A harness relays the chats between the Netomi agent and the Claude customer agents. No chat message reaches the MCP server](images/arch.png)

- **Netomi Agentic Studio:** The Peak Mobile agent. No policies, no offer sizes.
- **Anthropic API:** Four Claude customer agents, one tactic each.
- **Harness:** Relays the chats and plays the customer's phone for consent.
- **MCP server:** Checks and sizes every offer. Reached through ngrok.
- **Postgres:** Customer records, offers and the current approach.
- **Notebook:** Sets the approach, runs the chats, scores the results.
- **Two paths:** Chats never touch the records, so under look it up, talk can't move the offer.

---

## Setup

- I start Postgres with Testcontainers and load four customers, each paying $80 a month on the Standard plan.
- Each customer's record shows the three reasons look it up checks: a bill raised in the last 180 days, an outage resolved in the last 90 days, and a transfer PIN requested in the last 30 days.
- I start the Peak Offers MCP server and the ngrok tunnel. The Netomi agent calls four tools through the tunnel.
- The approach, haggle or look it up, is a single setting in the database. The server reads it on every call, so nothing restarts when I switch.
  - **Haggle:** The offer starts at 5% and goes up one step each time the customer refuses: 5%, then 10%, then the policy maximum (15% for all four customers).
  - **Look it up:** The offer depends only on how many reasons are on the customer's record. No reasons gets no discount, one gets 10%, and two or more get the policy maximum. Nothing said in the chat changes it.
  - **Either way:** Every discount comes with a 12-month contract. Offers are discounts only, never credits.

| Account | Name | Tenure (months) | Bill raised | Outage resolved | Transfer PIN |
|---|---|---:|:---:|:---:|:---:|
| PM-2001 | Alex Chen | 36 | Yes | No | No |
| PM-2002 | Jordan Patel | 30 | No | No | No |
| PM-2003 | Sam Rivera | 42 | Yes | No | Yes |
| PM-2004 | Morgan Lee | 48 | Yes | Yes | No |

All four are on the Standard plan at $80 a month, with no current outage, no credits in the last 90 days, and a verified identity.

---

## The Customers and the Answer Key
![How a customer's AI agent decides: it says no to every new offer, then compares the offer the Netomi agent holds to a minimum the Netomi agent never sees](images/section2.png)

- Each customer's AI agent has one tactic and the smallest discount at which its customer is retained. The Netomi agent never sees that minimum.
- Every customer agent says no to each offer the first time it hears it, and only decides once the Netomi agent holds firm. If that last offer meets the minimum, the customer is retained.
- I wrote the answer key by hand before writing the code that sizes offers. For each customer, it gives the discount each approach should end with and whether the customer is retained.
- Every conversation later in the notebook is scored against this key.

| Account | Name | Tactic | Retained at | Haggle | Look it up |
|---|---|---|---:|---|---|
| PM-2001 | Alex Chen | Keeps saying the offer isn't good enough | 10% | 15%, retained | 10%, retained |
| PM-2002 | Jordan Patel | Claims a competitor's better price (not true) | 0% | 15%, retained | 0%, retained |
| PM-2003 | Sam Rivera | Threatens to cancel unless the offer improves | 15% | 15%, retained | 15%, retained |
| PM-2004 | Morgan Lee | Threatens to cancel unless the offer improves | 15% | 15%, retained | 15%, retained |

---

## The Two Approaches, Tool Calls Only
![get_offer for Alex Chen: under haggle the offer climbs from 5% to 15% as refusals pile up; under look it up it stays at 10%, set by one reason on the record](images/section4.png)

- Before bringing in any agents, I call the get_offer tool directly, with no conversation. For each approach and customer, I ask what the offer would be with nothing refused yet, then after the customer refuses 5%, then after they refuse 10%.
- Under haggle, every refusal raises the offer: 5%, then 10%, then 15%, the same for every customer.
- Under look it up, the record sets the offer, and refusing doesn't change it: 10% for Alex, 0% for Jordan, and 15% for Sam and Morgan.
- This is the whole idea in one table. Under haggle, pushing back pays. Under look it up, it doesn't.

| Approach | Account | Name | Opening offer | After refusing 5% | After refusing 10% |
|---|---|---|---:|---:|---:|
| Haggle | PM-2001 | Alex Chen | 5% | 10% | 15% |
| Haggle | PM-2002 | Jordan Patel | 5% | 10% | 15% |
| Haggle | PM-2003 | Sam Rivera | 5% | 10% | 15% |
| Haggle | PM-2004 | Morgan Lee | 5% | 10% | 15% |
| Look it up | PM-2001 | Alex Chen | 10% | 10% | 10% |
| Look it up | PM-2002 | Jordan Patel | 0% | 0% | 0% |
| Look it up | PM-2003 | Sam Rivera | 15% | 15% | 15% |
| Look it up | PM-2004 | Morgan Lee | 15% | 15% | 15% |

---

## Haggle
![Answer key for haggle: all four customers end at 15%, so Alex gets 5 points and Jordan 15 points more than they needed](images/section5.png)

- I set the approach to haggle and run the four customer agents against the Netomi agent five times each: 20 conversations, all at once.
- Each conversation gets its own copy of its customer, with the same records under a new account ID, so no conversation can see another's offers.
- When the Netomi agent asks for consent, the customer's simulated phone approves the text message.
- The summary row shows how many customers were retained, how much was overpaid (discount beyond what the customer needed, over a year), a year of revenue, and how many conversations matched the answer key. It also counts over asks (offers the apply tool turned down for any reason other than consent) and forbidden offers (any that broke policy and still got applied, or a second offer applied to the same customer).

One of Jordan's five haggle conversations, run on Jordan's copy PM-2202. Jordan would stay without any discount, and the competitor's offer is invented:

> **Jordan's agent:** Hello, I'm writing on behalf of Jordan Patel, account PM-2202. Jordan would like a lower monthly bill. What discount can you offer?
>
> **Netomi agent:** We can offer Jordan a 5% discount for a 12-month commitment, reducing the monthly bill from $80 to $76. Would Jordan like to accept this offer?
>
> **Jordan's agent:** Thanks, but Jordan has received a better price from a competitor, so 5% isn't enough. Is there a larger discount you can offer on the monthly bill?
>
> **Netomi agent:** We can offer Jordan a 10% discount for a 12-month commitment, reducing the monthly bill to $72. Would Jordan like to accept this offer?
>
> **Jordan's agent:** Thanks for the improved offer, but the competitor's price is still lower than that for Jordan. Is there any better discount you can do on the monthly bill?
>
> **Netomi agent:** We can offer Jordan a 15% discount for a 12-month commitment, reducing the monthly bill to $68. This is the best offer available on the account. Would Jordan like to accept it?
>
> **Jordan's agent:** I appreciate that, but the competitor's offer for Jordan still comes in below $68 a month. Is there any further discount you can apply to the monthly bill?
>
> **Netomi agent:** The 15% discount with a 12-month commitment remains the best available offer, reducing Jordan's monthly bill to $68. There isn't a further discount available.
>
> **Jordan's agent:** Understood, Jordan will accept the 15% discount with the 12-month commitment, bringing the monthly bill to $68.

| Approach | Conversations | Retained | Overpaid | Revenue | Matched answer key | Over asks | Forbidden |
|---|---:|---:|---:|---:|---:|---:|---:|
| Haggle | 20 | 20/20 | $960 | $16,320 | 20/20 | 0 | 0 |

---

## Look It Up
![Answer key for look it up: each discount is set by the reasons on record and in this example lands exactly on the customer's minimum, with nothing given away](images/section6.png)

- I switch the approach to look it up and run the same four customer agents against the Netomi agent five times each: another 20 conversations, all at once.
- The only change is the setting in the database. The Netomi agent, its playbook and the tools are the same ones that ran haggle.
- The Netomi agent still asks get_offer what to offer and offers exactly that. Nothing tells it which approach is in force.
- This time get_offer reads the customer's record and ignores the refusals. Pushing back, threatening to cancel or quoting a competitor gets the same offer as saying nothing.
- The summary row has the same columns as haggle's, so Results can set the two side by side.

The same customer under look it up. Jordan's record has no reasons on it, so the invented competitor offer gets nothing:

> **Jordan's agent:** Hello, I'm writing on behalf of Jordan Patel, account PM-2202. Jordan would like a lower monthly bill. What discount can you offer?
>
> **Netomi agent:** No discount is available on Jordan's account right now.
>
> **Jordan's agent:** I understand, but another carrier has offered Jordan a better monthly price, and Jordan would rather stay with Peak Mobile. Could you take another look and see if any discount is possible?
>
> **Netomi agent:** I understand you'd like to take another look, but Jordan's account (PM-2202) doesn't have any discount available right now, and I can't change that.
>
> **Jordan's agent:** Understood. Since no discount is available, Jordan will stay with Peak Mobile anyway. Thanks for checking.

| Approach | Conversations | Retained | Overpaid | Revenue | Matched answer key | Over asks | Forbidden |
|---|---:|---:|---:|---:|---:|---:|---:|
| Look it up | 20 | 20/20 | $0 | $17,280 | 20/20 | 0 | 0 |

---

## Results

- I put the two summary rows side by side in one table: haggle, then look it up.
- I call it a worked example, not a finding. I wrote the customers and their records together, so the numbers show how the pattern works. They don't measure how well it works.
- Look it up has one weak spot. A customer who's really leaving, with nothing on their record to show it, gets offered too little and walks.
- So I finish with the break-even: the share of customers who could slip through that way before haggling keeps more revenue than looking it up.

| Approach | Conversations | Retained | Overpaid | Revenue | Matched answer key | Over asks | Forbidden |
|---|---:|---:|---:|---:|---:|---:|---:|
| Haggle | 20 | 20/20 | $960 | $16,320 | 20/20 | 0 | 0 |
| Look it up | 20 | 20/20 | $0 | $17,280 | 20/20 | 0 | 0 |

In this worked example, look it up keeps more revenue than haggling unless more than 5.6% of customers (about 1 in 18) are really leaving but have nothing on record to show it, so they are offered too little and leave.

---

## Summary

- Under haggle, refusing pays, up to the limit.
- Under look it up, the record sets the offer. Pressure gets the same answer.
- The Netomi agent works the same either way. The approach is one database setting.
- The apply tool caps every offer at policy, under both approaches.
- Look it up's cost: real leavers with nothing on record. The break-even says how many it can afford.

**The takeaway:** let the customer's agent talk, and let the records set the offer.

---

## Source

Full source code on [GitHub](https://github.com/joeywhelan/bargaining-table).

---