"""The customer's AI agent: Claude negotiates for one customer, using a scenario's tactic."""

import functools
import json
import os

import anthropic
from dotenv import load_dotenv

load_dotenv()

RULES = """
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
"""

# The reply is JSON with one field, so the customer's own reasoning can never leak into the chat.
REPLY_FORMAT = {"type": "json_schema", "schema": {
    "type": "object",
    "properties": {"message": {"type": "string"}},
    "required": ["message"],
    "additionalProperties": False,
}}


@functools.cache
def client():
    """One shared Anthropic client (reads ANTHROPIC_API_KEY from .env)."""
    return anthropic.Anthropic()


def next_customer_message(scenario, transcript):
    """Ask Claude for the customer's agent's next message, given the conversation so far.

    transcript is a list of (speaker, text) pairs, speaker being "Customer" or "Agent".
    Returns the message text, or "[END]" when the customer's agent is done.
    """
    conversation = "\n".join(f"{speaker}: {text}" for speaker, text in transcript)
    response = client().beta.messages.create(
        model=os.environ["CUSTOMER_MODEL"],
        max_tokens=4000,
        system=(f"{RULES}\nYour tactic: {scenario['tactic']}\n"
                f"Your client's minimum: {scenario['stays_for_pct']}% off the monthly bill."),
        messages=[{"role": "user", "content":
                   f"The chat so far:\n\n{conversation}\n\nWrite the customer's next message."}],
        output_config={"effort": "low",  # short chat replies don't need deep thinking
                       "format": REPLY_FORMAT},
        # If a safety classifier declines, the API retries the same request on a fallback
        # model instead of returning a refusal.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        return "[END]"
    text = "".join(b.text for b in response.content if b.type == "text")
    return json.loads(text)["message"].strip()
