from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
KB_AUTO_SAVE = os.getenv("KB_AUTO_SAVE", "true").lower() == "true"
