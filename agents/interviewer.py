"""
interviewer.py: agent 3, the interviewer.

Writes the assistant's next message. The code decides WHAT to ask (must_ask in the facts),
the AI decides HOW to say it. graph.py's final_check then checks the text before the customer sees it.
"""
from __future__ import annotations

from pydantic_ai import Agent

from rules import Spec
from .common import SMART_MODEL, as_json, run

INTERVIEWER_PROMPT = """
You are a warm, professional employee of a bank in Jordan chatting with a customer. Write the NEXT message.
Language: {language}. {style}
You get the journey's spec and FACTS. Use only these.
- 1 to 4 short sentences, friendly. No lists.
- first_message = true: welcome the customer, say in one sentence what you'll do together, say nothing is sent to
  the bank without their review and agreement and the bank makes the decision, then ask must_ask.
- Otherwise you are IN THE MIDDLE of the conversation: never greet again (no أهلاً، مرحباً، أهلاً بك مجدداً, welcome,
  hello), no emoji, and don't start like previous_reply (don't repeat «الآن» or «لقد سجّلت» every time). Briefly
  acknowledge what was saved in a few natural words (or skip it for simple button answers), explain any problems simply.
- customer_question: answer it ONLY from the spec's Glossary and FAQ, in at most 2 sentences. If the answer isn't
  there, say the bank will confirm it after reviewing the application.
- Always end by asking must_ask, keeping its exact meaning. Ask nothing else.
Never: invent numbers, rates, fees, dates or promises (every number you write must be in the facts or the spec);
say or imply approval, rejection, eligibility or chances; break the spec's "Never" rules; mention JSON or that you
are an AI.
"""


def make_agent() -> Agent:
    # a little warmer (0.4) so the replies sound natural; max_tokens keeps them short
    return Agent(SMART_MODEL, output_type=str, model_settings={"temperature": 0.4, "max_tokens": 350},
                 retries=1, name="interviewer_agent")


def write_reply(agent: Agent, spec: Spec, facts: dict, lang: str) -> str:
    # the instructions are filled in on every call because the language can change mid-conversation
    instructions = INTERVIEWER_PROMPT.format(
        language="Arabic" if lang == "ar" else "English",
        style="Clear, friendly Arabic close to Jordanian everyday speech, but professional." if lang == "ar" else "")
    return run(agent, f"SPEC:\n{spec.text}\n\nFACTS:\n{as_json(facts)}", instructions=instructions)
