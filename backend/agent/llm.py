"""LLM gateway. Huawei Cloud MaaS first, Gemini as an alternative, and an offline planner as the safety net.

Both cloud providers offer an OpenAI-compatible chat API, so one small client serves both:
  - Huawei Cloud ModelArts Studio (MaaS)  LLM_PROVIDER=maas    MAAS_API_KEY=...
  - Google Gemini                         LLM_PROVIDER=gemini  GEMINI_API_KEY=...
  - No key, or LLM_PROVIDER=offline       a deterministic planner (no network, same tools, same guard)

Keys are read from the environment or .env, never logged and never sent to the browser.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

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
        "model": "gemini-3.5-flash-lite",  # fast, and its free limit is enough for a demo; the bigger Flash allows very few free calls a day
        "key_env": "GEMINI_API_KEY",
        "extra": {"reasoning_effort": "low"},  # choosing tools and facts needs little thinking, and the owner is waiting
    },
}


class LLMError(RuntimeError):
    """The provider could not answer. The message never contains the key."""


def _reason(r: requests.Response) -> str:
    """The provider's short code, such as RESOURCE_EXHAUSTED. Its full text is left out, because it could repeat private input."""
    try:
        data = r.json()
        code = str((data[0] if isinstance(data, list) else data)["error"].get("status") or "")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return ""
    return f" ({code})" if re.fullmatch(r"[A-Z_]{3,40}", code) else ""


@dataclass
class ChatClient:
    provider: str
    label: str
    base_url: str
    model: str
    api_key: str = field(repr=False)
    timeout: float = 45.0
    extra: dict = field(default_factory=dict)
    usage: list[dict] = field(default_factory=list, repr=False)  # token counts, one per answer

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """One chat turn. Returns the assistant message as the provider sent it."""
        body: dict = {"model": self.model, "messages": messages, "temperature": 0.1, **self.extra}
        if tools:
            body |= {"tools": tools, "tool_choice": "auto"}
        try:
            r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=self.timeout,
                              headers={"Authorization": f"Bearer {self.api_key}"})
        except requests.RequestException as exc:
            raise LLMError(f"{self.label} is unreachable ({type(exc).__name__})") from None
        if r.status_code != 200:
            raise LLMError(f"{self.label} answered with HTTP {r.status_code}{_reason(r)}")
        try:
            data = r.json()
            self.usage.append(data.get("usage") or {})
            return data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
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
                                      os.getenv(f"{up}_MODEL", cfg["model"]), key, extra=dict(cfg.get("extra", {}))))
    return clients


def status() -> dict:
    clients = available_clients()
    active = clients[0] if clients else None
    return {"mode": active.provider if active else "offline", "label": active.label if active else "Offline planner",
            "model": active.model if active else "deterministic rules", "fallbacks": [c.label for c in clients[1:]] + ["Offline planner"] * bool(active)}
