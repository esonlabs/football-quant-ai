"""StatsBomb Open Data provider (Phase 7).

StatsBomb's free open-data releases are hosted on GitHub; we do NOT
hit a paid API in this mode. xG fields are first-class when present
in the open data.

We do not implement fixtures / injuries / lineups via this channel
because StatsBomb open data is event-level (shot / pass / etc.) and
is provided for a curated list of competitions. We expose `get_xg`
only.
"""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any, Optional

from .base_provider import (
    BaseFootballProvider,
    ProviderResult,
    env_str,
)
from .provider_mapper import map_xg
from .provider_rate_limit import cached_call

log = logging.getLogger(__name__)


STATS_BOMB_OPEN_DATA_RELEASES = (
    "https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/2/90.json",
    "https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/11/90.json",
    "https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/7/90.json",
)


class StatsBombProvider(BaseFootballProvider):
    provider_name = "statsbomb"
    is_paid = False
    capabilities = ("xg",)

    def __init__(self) -> None:
        super().__init__()
        self._api_key = env_str("STATSBOMB_API_KEY")
        self._mode = env_str("STATSBOMB_DATA_MODE", "open_data")

    def is_configured(self) -> bool:
        return True  # open-data mode is always "configured"

    def mode(self) -> str:
        return self._mode

    def _request(self, url: str) -> tuple[int, Any]:
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310
                body = resp.read().decode("utf-8", errors="ignore")
                try:
                    return int(resp.status), json.loads(body)
                except json.JSONDecodeError:
                    return int(resp.status), body
        except urllib.error.HTTPError as exc:
            return int(exc.code or 0), {"error": exc.read().decode("utf-8", errors="ignore")}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return 0, {"error": str(exc)}

    @cached_call(endpoint="xg", cost_estimate=0.0)
    def get_xg(self, provider_match_id: str) -> ProviderResult:
        # The public open-data repository exposes matches/<competition>/<season>.json
        # then events/<match_id>.json. We attempt to fetch the match-level
        # summary; if absent, we return an empty marker — **we do not
        # invent numbers.**
        urls = [
            f"https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/{provider_match_id}.json",
            f"https://raw.githubusercontent.com/statsbomb/open-data/master/data/events/{provider_match_id}.json",
        ]
        for u in urls:
            status, payload = self._request(u)
            if status == 200 and isinstance(payload, list):
                # events file — count shots with shot_statsbomb_xg
                home_xg = 0.0
                away_xg = 0.0
                home_team = ""
                away_team = ""
                for ev in payload:
                    if ev.get("type", {}).get("name") == "Shot":
                        try:
                            xg = float(ev.get("shot", {}).get("statsbomb_xg") or 0.0)
                        except (TypeError, ValueError):
                            xg = 0.0
                        team = (ev.get("team") or {}).get("name")
                        if team and not home_team:
                            home_team = team
                        if team and team != home_team and not away_team:
                            away_team = team
                        if team == home_team:
                            home_xg += xg
                        elif team == away_team:
                            away_xg += xg
                if home_xg or away_xg:
                    return ProviderResult(
                        success=True,
                        data=[map_xg(self.provider_name, {
                            "match_id": provider_match_id,
                            "home_team": home_team,
                            "away_team": away_team,
                            "home_xg": round(home_xg, 3),
                            "away_xg": round(away_xg, 3),
                        })],
                        provider=self.provider_name,
                        data_quality="ok",
                    )
        return ProviderResult(
            success=True,
            data=[],
            provider=self.provider_name,
            data_quality="empty",
            meta={"note": "statsbomb_open_data_no_xg_for_match"},
        )

    def get_fixtures(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_match_detail(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_injuries(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_lineups(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_odds(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()
