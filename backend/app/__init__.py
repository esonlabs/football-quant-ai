"""Football Quant AI application package.

Load the repository-level ``.env`` before importing modules that read
configuration at import time (JWT, OAuth and billing modules in particular).
Real process environment variables always take precedence.
"""
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)
