"""Team name normalisation.

The same team can appear under different aliases across sources ("Man Utd"
vs "Manchester United", "Bayern" vs "Bayern Munich", "Türkiye" vs "Turkey").
This module loads a JSON alias dictionary and applies NFKC + strip
normalisation so downstream matching is reliable.
"""
from __future__ import annotations

import json
import logging
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

ALIAS_FILE = Path(__file__).resolve().parent / "team_aliases.json"


@lru_cache(maxsize=1)
def _load_aliases() -> dict[str, str]:
    if not ALIAS_FILE.exists():
        log.warning("team_aliases.json missing at %s; using empty dict", ALIAS_FILE)
        return {}
    try:
        with open(ALIAS_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("Could not load team_aliases.json: %s", exc)
        return {}


def normalize_team_name(name: Optional[str]) -> Optional[str]:
    """Return a canonical team name or None.

    - Non-string / empty -> None
    - NFKC unicode normalisation
    - Whitespace stripped and collapsed
    - Alias dictionary applied (case-insensitive match)
    """
    if name is None:
        return None
    if not isinstance(name, str):
        return None
    s = name.strip()
    if not s:
        return None
    s = unicodedata.normalize("NFKC", s)
    s = " ".join(s.split())  # collapse whitespace

    aliases = _load_aliases()
    # Direct match first
    if s in aliases:
        return aliases[s]
    # Case-insensitive match
    lowered = s.casefold()
    for k, v in aliases.items():
        if k.casefold() == lowered:
            return v
    return s
