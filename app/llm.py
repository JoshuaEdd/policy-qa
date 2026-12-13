import logging

import httpx

from . import config

log = logging.getLogger("llm")


class LLMError(Exception):
    """Raised when no provider could give us an answer."""


def _call(provider: dict, system: str, user: str) -> str:
    body = {
        "model": provider["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if "googleapis.com" in provider["base_url"]:
        body["reasoning_effort"] = "low"        # Gemini only; other providers may reject it
    response = httpx.post(
        provider["base_url"].rstrip("/") + "/chat/completions",
        headers={"Authorization": f"Bearer {provider['key']}"},
        json=body,
        timeout=25,
    )
    if response.status_code != 200:
        raise LLMError(f"HTTP {response.status_code}")
    return response.json()["choices"][0]["message"]["content"]


def complete(system: str, user: str) -> str:
    if not config.PROVIDERS:
        raise LLMError("No model provider configured: set LLM_BASE_URL, LLM_MODEL and LLM_API_KEY")
    errors = []
    for provider in config.PROVIDERS:
        try:
            text = _call(provider, system, user)
            log.info("Answered by %s", provider["name"])
            return text
        except (httpx.HTTPError, LLMError, KeyError, ValueError) as e:
            errors.append(f"{provider['name']}: {e}")
            log.warning("%s failed (%s), trying next provider", provider["name"], e)
    raise LLMError("All providers failed: " + "; ".join(errors))