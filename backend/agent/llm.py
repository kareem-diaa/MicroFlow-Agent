"""LLM gateway. Huawei Cloud MaaS first, Gemini as an alternative, and an offline planner as the safety net.

Both cloud providers offer an OpenAI-compatible chat API, so one small client serves both:
  - Huawei Cloud ModelArts Studio (MaaS)  LLM_PROVIDER=maas    MAAS_API_KEY=...
  - Google Gemini                         LLM_PROVIDER=gemini  GEMINI_API_KEY=...
  - No key, or LLM_PROVIDER=offline       a deterministic planner (no network, same tools, same guard)

Keys are read from the environment or .env, never logged and never sent to the browser.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import requests

PROVIDERS = {
    "maas": {
        "label": "Huawei Cloud MaaS",
        "base_url": "https://api-ap-southeast-1.modelarts-maas.com/openai/v1",
        "model": "glm-5.3",
        "key_env": "MAAS_API_KEY",
    },
    "gemini": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-3.8-flash",
        "key_env": "GEMINI_API_KEY",
    },
}


class LLMError(RuntimeError):
    """The provider could not answer. The message never contains the key."""


@dataclass
class ChatClient:
    provider: str
    label: str
    base_url: str
    model: str
    api_key: str
    timeout: float = 45.0

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """One chat turn. Returns the assistant message as the provider sent it."""
        body: dict = {"model": self.model, "messages": messages, "temperature": 0.1}
        if tools:
            body |= {"tools": tools, "tool_choice": "auto"}
        try:
            r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=self.timeout,
                              headers={"Authorization": f"Bearer {self.api_key}"})
        except requests.RequestException as exc:
            raise LLMError(f"{self.label} is unreachable ({type(exc).__name__})") from None
        if r.status_code != 200:
            raise LLMError(f"{self.label} answered with HTTP {r.status_code}")
        try:
            return r.json()["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise LLMError(f"{self.label} sent an unexpected response") from None


def available_clients() -> list[ChatClient]:
    """Clients to try, in order. An empty list means: use the offline planner."""
    wanted = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    names = [] if wanted == "offline" else list(PROVIDERS) if wanted == "auto" else [wanted] if wanted in PROVIDERS else []
    clients = []
    for name in names:
        cfg = PROVIDERS[name]
        key = os.getenv(cfg["key_env"], "").strip()
        if key:
            up = name.upper()
            clients.append(ChatClient(name, cfg["label"], os.getenv(f"{up}_BASE_URL", cfg["base_url"]).rstrip("/"),
                                      os.getenv(f"{up}_MODEL", cfg["model"]), key))
    return clients


def status() -> dict:
    clients = available_clients()
    active = clients[0] if clients else None
    return {"mode": active.provider if active else "offline", "label": active.label if active else "Offline planner",
            "model": active.model if active else "deterministic rules", "fallbacks": [c.label for c in clients[1:]] + ["Offline planner"] * bool(active)}
