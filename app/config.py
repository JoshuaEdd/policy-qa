import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # copies the values from .env into environment variables

ROOT = Path(__file__).resolve().parent.parent   # the policy-qa folder
POLICIES_DIR = ROOT / "policies"

PORT = int(os.getenv("PORT", "8000"))
TOP_K = int(os.getenv("TOP_K", "8"))


def _provider(prefix: str):
    """Read one provider's settings, e.g. prefix 'LLM2' reads LLM2_BASE_URL, LLM2_MODEL, LLM2_API_KEY."""
    base_url = os.getenv(f"{prefix}_BASE_URL", "").strip()
    model = os.getenv(f"{prefix}_MODEL", "").strip()
    key = os.getenv(f"{prefix}_API_KEY", "").strip()
    if base_url and model and key:
        return {"name": f"{prefix}:{model}", "base_url": base_url, "model": model, "key": key}
    return None


# Tried in this order; providers with missing settings are left out
PROVIDERS = [p for p in (_provider("LLM"), _provider("LLM2"), _provider("LLM3")) if p]