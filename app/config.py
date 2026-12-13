import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # copies the values from .env into environment variables

ROOT = Path(__file__).resolve().parent.parent   # the policy-qa folder
POLICIES_DIR = ROOT / "policies"

PORT = int(os.getenv("PORT", "8000"))
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
TOP_K = int(os.getenv("TOP_K", "8"))