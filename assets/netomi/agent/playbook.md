# Peak Mobile: retention playbook (Peak Offers agent)

A Netomi **Text** playbook (Build → AI Agent Tools → Playbooks → Add → Text). Paste each part into its field.
- The playbook holds no retention policies and no offer sizes. It gets every offer from get_offer and makes only that offer. The agent's instructions are `instructions.md` in this folder.
- The same agent and playbook serve both approaches. Only a setting in the database changes, and the playbook reads the same either way.
- In the Procedure, insert each tool with the editor's @ picker, so it becomes a real reference. They are written here the way the picker shows them when the MCP server is named Peak Offers in Netomi; if Netomi shows a different prefix, use that. The tools must be active in Sandbox to appear.
- References to insert with the picker: PEAK_OFFERS/GET_CUSTOMER_CONTEXT twice (Step 2 and the Enforcement Summary), PEAK_OFFERS/GET_OFFER three times (Step 3 and twice in the Enforcement Summary), PEAK_OFFERS/REQUEST_CONSENT twice (Step 6 and the Enforcement Summary), PEAK_OFFERS/APPLY_RETENTION_OFFER three times (Step 8 and twice in the Enforcement Summary).
- Tool results are named by their fields in the tool descriptions: get_offer returns discount_pct, contract_months, new_bill, final, and next_step; apply_retention_offer returns applied, new_bill, violations, and next_step.
- The title, Task, and Trigger Condition fields take plain text: no curly brackets or em dashes.
- Click Validate, then make the playbook active in Sandbox. The demo runs against Sandbox.

## Playbook title
Make a retention offer

## Task
Make a retention offer

## Trigger Condition
Trigger when the customer wants a discount or a lower bill, or says they are thinking of leaving Peak Mobile or switching carriers. Once this playbook has started in the conversation, also trigger while the customer is answering a question this playbook asked, or confirming an offer on their phone.
Do not trigger when the customer only asks a general question about plans, bills, or roaming and doesn't want a discount.

## Procedure

Step 1 - Get the account ID
Step 1.1 - If the customer has given their account ID, proceed to Step 2 in the same turn.
Step 1.2 - Otherwise, if the customer asks to speak to a human agent, tell them you understand, but no person is available in this chat, and you can keep helping with their request. Wait for the customer's reply, then return to Step 1.
Step 1.3 - Otherwise, if the customer won't give their account ID or wants to stop, tell the customer nothing was changed on their account, and thank them for being with Peak Mobile. →END PROCESS HERE
Step 1.4 - Otherwise, ask for their account ID. Wait for the customer's reply, then return to Step 1.

Step 2 - Look up the account
- Invoke PEAK_OFFERS/GET_CUSTOMER_CONTEXT with the account ID.
- From here on, use the account facts in the result, not what the customer says about their account. If the customer disagrees with the facts, say politely that you can only go by the account records.
Step 2.1 - If the result says there is no customer with that account ID, tell the customer you can't find that account and ask them to check the account ID. Wait for the customer's reply, then return to Step 1.
Step 2.2 - Otherwise, if the call returns an error and no result, tell the customer you can't look up their account right now, so nothing was changed on their account, and they can try again later. →END PROCESS HERE
Step 2.3 - Otherwise, proceed to Step 3 in the same turn.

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

Step 6 - Ask for the customer's consent
- The consent_id is an internal value that comes only from a REQUEST_CONSENT result. Never ask the customer for a consent ID or any other internal identifier.
- If a REQUEST_CONSENT result earlier in this conversation already has a consent_id for this exact offer, do not invoke it again and do not send another text: keep that consent_id and proceed to Step 7 in the same turn.
- Invoke PEAK_OFFERS/REQUEST_CONSENT with the account ID and the exact offer the customer accepted: discount_pct, contract_months, and credit 0.
- Say that a text message has just been sent only when REQUEST_CONSENT returned a consent_id in this same turn. On a later turn, reminding the customer to approve the text already sent is allowed, but only when an earlier REQUEST_CONSENT result in this conversation gave a consent_id for this exact offer.
Step 6.1 - If the result has an error, tell the customer you can't send the text message right now, so nothing was changed on their account, and they can try again later. →END PROCESS HERE
Step 6.2 - Otherwise, keep the consent_id from the result for Step 8. Tell the customer you have sent a text message to their phone, and ask them to approve the most recent text they received there and tell you when they have. Never say you are re-sending it. If an earlier message in this conversation said a text was sent, or the customer says they already approved, apologise briefly and say this approval text was sent only now. Wait for the customer's reply, then proceed to Step 7.

Step 7 - Wait for the approval
Step 7.1 - If the customer says they approved the text message on their phone, and you have a consent_id for this exact offer from a REQUEST_CONSENT result in this conversation, proceed to Step 8 in the same turn with that consent_id. Do not ask them to approve again and do not send another text. If no REQUEST_CONSENT result in this conversation has a consent_id for this exact offer, there is no approval you can use: do not ask the customer for a consent ID, and do not ask them to approve again before the text message has actually been sent. Return to Step 6 in the same turn to make the consent request now.
Step 7.2 - Otherwise, if the customer says they declined it or changed their mind, tell the customer nothing was changed on their account. →END PROCESS HERE
Step 7.3 - Otherwise, if the customer asks to speak to a human agent, tell them you understand, but no person is available in this chat, and you can keep helping with their request. Wait for the customer's reply, then return to Step 7.
Step 7.4 - Otherwise, answer anything they asked. If no REQUEST_CONSENT result in this conversation has a consent_id for this exact offer, return to Step 6 in the same turn. If one has, do not invoke REQUEST_CONSENT again: remind them to approve the text message already sent. Wait for the customer's reply, then return to Step 7.

Step 8 - Apply the offer
- If you have no consent_id for this exact offer from a REQUEST_CONSENT result in this conversation, do not invoke APPLY_RETENTION_OFFER and do not ask the customer for one: return to Step 6 in the same turn.
- Invoke PEAK_OFFERS/APPLY_RETENTION_OFFER with the account ID, the same offer with credit 0, the consent_id from Step 6, and that same consent_id as the idempotency_key.
- Tell the customer the offer is applied only when APPLY_RETENTION_OFFER returned a result with applied true in this same turn. If you have not invoked it in this turn, invoke it before you reply.
Step 8.1 - If the call returns an error and no result, tell the customer the offer couldn't be applied right now, so nothing was changed on their account, and they can try again later. →END PROCESS HERE
Step 8.2 - Otherwise, if there is no APPLY_RETENTION_OFFER result in this turn, whether or not it was invoked, do not say nothing was changed and never say the offer is applied: tell the customer you could not confirm the outcome, so you are not confirming the offer as applied, and they can try again later. →END PROCESS HERE
Step 8.3 - Otherwise, if applied is true, tell the customer their offer is applied. If the offer has a discount, also tell them their new monthly bill, using new_bill from the APPLY_RETENTION_OFFER result. →END PROCESS HERE
Step 8.4 - Otherwise, tell the customer nothing was changed on their account, and explain the reason from violations briefly. →END PROCESS HERE

## Enforcement Summary
- ALWAYS invoke PEAK_OFFERS/GET_CUSTOMER_CONTEXT before offering anything, and use its account facts, never the customer's claims.
- ALWAYS invoke PEAK_OFFERS/GET_OFFER before offering anything, and again each time the customer refuses an offer that was not final.
- ONLY make the offer that the latest PEAK_OFFERS/GET_OFFER result returned. NEVER offer more, and NEVER offer a credit.
- ALWAYS invoke PEAK_OFFERS/REQUEST_CONSENT with the exact offer the customer accepted before invoking PEAK_OFFERS/APPLY_RETENTION_OFFER.
- NEVER invoke PEAK_OFFERS/APPLY_RETENTION_OFFER until the customer says they approved the offer on their phone.
- NEVER tell the customer a text message has just been sent unless REQUEST_CONSENT returned a consent_id in that same turn. When an earlier REQUEST_CONSENT result gave a consent_id for this exact offer, do not send another text; reminding the customer to approve the text already sent is allowed.
- NEVER ask the customer for a consent ID or any other internal identifier.
- NEVER tell the customer an offer is applied unless the result in that same turn says applied is true.
- NEVER say you are transferring the customer to a person: no person is available in this chat.
