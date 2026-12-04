"""
agents/: the AI part. Everything that calls OpenAI is in this folder.

  common.py          shared setup: models, AI_ON, run(), AIError  (read this first)
  spec_reader.py     the AI reads spec.md and lists the questions (once, when the app starts)
  guard.py           agent 1: is the customer's message safe? what do they want?
  extractor.py       agent 2: which answers are in the message? (proposals only, with the exact words as proof)
  interviewer.py     agent 3: writes the assistant's next message
  document_reader.py agent 4: reads an uploaded document (e.g. the ID)

None of the agents can save or send anything. They return proposals and text; the code in graph.py decides.
Every agent gets the full spec.md text on every call, so changing spec.md changes their behaviour.

This file is the front door: main.py and graph.py import from "agents" exactly like before.
"""
from __future__ import annotations

from rules import Spec
from . import document_reader, extractor, guard, interviewer
from .common import AI_ON, WRITE_REPLIES_WITH_AI, AIError
from .document_reader import DocumentReading
from .extractor import Extraction
from .guard import GuardResult
from .spec_reader import read_spec


class AI:
    """The four agents. graph.py calls these four methods and nothing else."""

    def __init__(self):
        self.guard_agent = guard.make_agent()
        self.extractor_agent = extractor.make_agent()
        self.interviewer_agent = interviewer.make_agent()
        self.document_agent = document_reader.make_agent()

    def check(self, spec: Spec, facts: dict) -> GuardResult:
        return guard.check(self.guard_agent, spec, facts)

    def extract(self, spec: Spec, facts: dict) -> Extraction:
        return extractor.extract(self.extractor_agent, spec, facts)

    def write_reply(self, spec: Spec, facts: dict, lang: str) -> str:
        return interviewer.write_reply(self.interviewer_agent, spec, facts, lang)

    def read_document(self, facts: dict, data: bytes, content_type: str) -> DocumentReading:
        return document_reader.read_document(self.document_agent, facts, data, content_type)


def start_ai() -> AI | None:
    """No key → no AI: the app still works with buttons and fixed replies."""
    return AI() if AI_ON else None


__all__ = ["AI", "AIError", "WRITE_REPLIES_WITH_AI", "read_spec", "start_ai"]
