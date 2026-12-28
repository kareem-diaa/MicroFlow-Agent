"""Checks the LLM key in .env with one small question and one tool call. Prints the result, never the key.

    python scripts/check_llm.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backend.config  # noqa: E402,F401  (loads .env)
from backend.agent.llm import LLMError, available_clients  # noqa: E402
from backend.agent.tools import TOOLS  # noqa: E402

clients = available_clients()
if not clients:
    sys.exit("No key found. Copy .env.example to .env and add MAAS_API_KEY or GEMINI_API_KEY.")
for client in clients:
    try:
        reply = client.chat([{"role": "user", "content": "When will the business run out of cash? Use a tool."}], [TOOLS["get_cash_forecast"].as_openai()])
        used = bool(reply.get("tool_calls"))
        print(f"{client.label} ({client.model}): connected, tool calling {'works' if used else 'was not used'}")
    except LLMError as exc:
        print(f"{client.label} ({client.model}): {exc}")
