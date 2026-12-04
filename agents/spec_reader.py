"""
spec_reader.py: the AI reads spec.md and turns it into the list of questions.

It runs once when the app starts. If spec.md hasn't changed since last time (same sha256 fingerprint),
it reuses what it understood then, saved in spec_understood.json.
"""
from __future__ import annotations

import hashlib # Generates a SHA256 fingerprint to detect changes in spec.md
import json # reads and saves the AI's understanding.
import logging # Displays progress messages
from pathlib import Path # Handles file paths

from pydantic_ai import Agent

from rules import Spec, problems_in_spec
from .common import AI_ON, SPEC_MODEL, as_json, run

log = logging.getLogger("agents")

PROJECT = Path(__file__).parent.parent   # the project folder (one level above agents/)
SPEC_FILE = PROJECT / "spec.md"  #  Original requirements written in spec.md.
SPEC_MEMORY = PROJECT / "spec_understood.json"   # what the AI understood last time (and for which text)

SPEC_READER_PROMPT = """
You read the requirements of a bank journey, written in plain English by the business, and list them in the exact
structure requested, so an application assistant can ask them. Never invent anything that is not in the text.

- title: the journey's title, Arabic and English. intro: 1-2 sentences for the customer, written as the assistant
  speaking ("I'll help you ..."), in clear friendly Arabic (Jordanian-friendly) and English. Mention that nothing is
  sent to the bank without their review and agreement, and that the bank makes the decision.
- forbidden_words: short phrases in Arabic AND English that would break the "Never" rules if a reply contained them
  (e.g. "approved", "تمت الموافقة", "guaranteed", "مضمون", "interest rate is").
- consent: the consent sentence in Arabic and English.
- sections: one per "###" heading under Questions (snake_case key, Arabic and English title).
- questions: one per piece of information, in the order written.
  key: snake_case English (loan_amount, net_salary, date_of_birth, national_id, mobile ...).
  type: money (amounts), months (periods), int (counts, years of service), date, choice (one of a list), yes_no,
  phone, email, national_id, passport, name (a person's full name), text (anything else).
  label and question in Arabic and English (short, friendly).
  choice options: value = snake_case English code, label in both languages.
  ask_if: "If X ..." means a condition on the earlier question X (equals one value, or one_of a list of values).
  Use the option value for choice questions and true/false for yes_no questions.
  min/max from ranges; min_age/max_age for ages; confirm=true when it says "confirm"; sensitive=true when it says
  "Sensitive"; help and why from the explanations; quick_amounts; quick_choices (value in months for periods).
  not_supported + not_supported_message: answers that stop the application, with the explanation to show.
- documents: one per document, with snake_case type, names, needed_if, months for a required period. When the text
  says to offer reading a document: read = the question keys it fills, sets = values the document itself proves
  (e.g. nationality = JO for a Jordanian ID), offer_in_section = the section key.
- checks: rules between two answers (e.g. net salary cannot be higher than gross salary → field net_salary,
  must_be lower_or_equal, other_field gross_salary, with a message asking which one to fix).
"""


def read_spec() -> Spec:
    """The AI reads spec.md once. If spec.md hasn't changed since last time, it reuses what it understood then."""
    text = SPEC_FILE.read_text(encoding="utf-8")
    fingerprint = hashlib.sha256(text.encode()).hexdigest()
    if SPEC_MEMORY.exists():
        saved = json.loads(SPEC_MEMORY.read_text(encoding="utf-8"))
        if saved.get("spec_md_sha256") == fingerprint:
            return finish_spec(Spec.model_validate(saved["understood"]), text)
    if not AI_ON:
        raise SystemExit("spec.md changed (or was never read). Put your OPENAI_API_KEY in .env so the AI can read it.")
    log.warning("spec.md changed: the AI is reading it...")
    reader = Agent(SPEC_MODEL, output_type=Spec, instructions=SPEC_READER_PROMPT, retries=2, name="spec_reader")
    spec = run(reader, text)
    SPEC_MEMORY.write_text(as_json({"spec_md_sha256": fingerprint, "understood": spec.model_dump(exclude_none=True)}),
                           encoding="utf-8")
    log.warning("Done. You can open spec_understood.json to see exactly what the assistant will ask.")
    return finish_spec(spec, text)


def finish_spec(spec: Spec, text: str) -> Spec:
    problems = problems_in_spec(spec)
    if problems:
        raise SystemExit("The AI's reading of spec.md has problems, please make the spec clearer:\n- " + "\n- ".join(problems))
    spec._text = text
    return spec
