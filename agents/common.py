"""
common.py: the things every agent needs. Read this file first.

- which model each agent uses (from .env)
- AI_ON: is there a real OpenAI key?
- run(): runs any agent and turns every failure into one error type (AIError)
- as_json(): turns the facts into text the model can read
"""
from __future__ import annotations

import asyncio
import json
import os
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from pydantic_ai import Agent

load_dotenv()
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

FAST_MODEL = os.getenv("FAST_MODEL", "openai:gpt-4o-mini")      # guard + extractor (every message)
SMART_MODEL = os.getenv("SMART_MODEL", "openai:gpt-4o-mini")    # interviewer (writes the replies)
VISION_MODEL = os.getenv("VISION_MODEL", "openai:gpt-4o-mini")  # document reader
SPEC_MODEL = os.getenv("SPEC_MODEL", "openai:gpt-4o")           # reads spec.md (only when it changes)

AI_ON = bool(os.getenv("OPENAI_API_KEY")) and "put-your-key" not in os.getenv("OPENAI_API_KEY", "")
WRITE_REPLIES_WITH_AI = os.getenv("NATURAL_REPLIES", "true").lower() != "false"

COLD = {"temperature": 0}  # same input → same output, for the agents that read and check


class AIError(Exception):
    pass


def run(agent: Agent, prompt, **kwargs):
    """Runs an agent and turns any failure (no internet, bad key, no credit...) into one error type."""
    try:
        if event_loop_is_running():
            # e.g. reading spec.md while uvicorn is starting: run_sync can't run inside a running loop,
            # so we run it in a separate worker thread and wait for the answer
            with ThreadPoolExecutor(max_workers=1) as worker:
                return worker.submit(lambda: agent.run_sync(prompt, **kwargs).output).result()
        return agent.run_sync(prompt, **kwargs).output
    except Exception as e:
        raise AIError(f"{agent.name}: {type(e).__name__}: {e}") from e


def event_loop_is_running():
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


def as_json(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1, default=str)
