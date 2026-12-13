import httpx

from . import config


class LLMError(Exception):
    """Raised whenever the model can't give us an answer (network, key, quota, bad reply)."""


def complete(system: str, user: str) -> str:
    if not config.LLM_API_KEY:
        raise LLMError("LLM_API_KEY is not set")
    try:
        response = httpx.post(
            config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
            json={
                "model": config.LLM_MODEL,
                "reasoning_effort": "low",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=40,
        )
    except httpx.HTTPError as e:
        raise LLMError(f"Could not reach the model provider: {type(e).__name__}") from e
    if response.status_code != 200:
        raise LLMError(f"Model provider returned HTTP {response.status_code}: {response.text[:200]}")
    return response.json()["choices"][0]["message"]["content"]