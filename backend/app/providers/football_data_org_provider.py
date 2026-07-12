"""football-data.org provider (Phase 7).

Free-tier friendly. Only implements the methods football-data.org
actually supports. Every other capability returns
`capability_not_supported`.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

from .base_provider import (
    BaseFootballProvider,
    ProviderResult,
    env_str,
)
from .provider_mapper import (
    map_fixture,
    map_live_odds,
    map_xg,
)
from .provider_rate_limit import cached_call

log = logging.getLogger(__name__)


class FootballDataOrgProvider(BaseFootballProvider):
    provider_name = "football_data_org"
    is_paid = False
    capabilities = ("fixtures", "match_detail")

    def __init__(self) -> None:
        super().__init__()
        self._api_key = env_str("FOOTBALL_DATA_ORG_KEY")
        self._base_url = env_str(
            "FOOTBALL_DATA_ORG_BASE_URL",
            "https://api.football-data.org/v4",
        ) or "https://api.football-data.org/v4"

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _request(self, path: str) -> tuple[int, Any]:
        url = f"{self._base_url}{path}"
        req = urllib.request.Request(url)
        req.add_header("X-Auth-Token", self._api_key or "")
        req.add_header("Accept", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310
                body = resp.read().decode("utf-8", errors="ignore")
                try:
                    return int(resp.status), json.loads(body)
                except json.JSONDecodeError:
                    return int(resp.status), body
        except urllib.error.HTTPError as exc:
            return int(exc.code or 0), {"error": exc.read().decode("utf-8", errors="ignore")}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return 0, {"error": str(exc)}

    @cached_call(endpoint="fixtures", cost_estimate=0.0)
    def get_fixtures(
        self,
        competition: str,
        season: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        # football-data.org uses competition codes (PL, PD, BL1, SA, FL1, …).
        # We accept the friendly name and best-effort map.
        comp_code = _code_map(competition)
        if not comp_code:
            return ProviderResult(
                success=False,
                data=[],
                error="competition_not_mapped",
                provider=self.provider_name,
                data_quality="empty",
            )
        params: dict[str, str] = {}
        if date:
            params["dateFrom"] = date
            params["dateTo"] = date
        if season:
            params["season"] = season
        qs = ("?" + urllib.parse.urlencode(params)) if params else ""
        status, payload = self._request(f"/competitions/{comp_code}/matches{qs}")
        if status != 200 or not isinstance(payload, dict):
            return ProviderResult(
                success=False,
                data=[],
                error=f"http_{status}",
                provider=self.provider_name,
                data_quality="empty",
                meta={"status_code": status},
            )
        raw_matches = payload.get("matches") or []
        mapped = [
            map_fixture(
                self.provider_name,
                {
                    "id": m.get("id"),
                    "competition": competition,
                    "season": season,
                    "match_date": (m.get("utcDate") or "")[:10],
                    "kickoff_time": m.get("utcDate"),
                    "home_team": (m.get("homeTeam") or {}).get("name"),
                    "away_team": (m.get("awayTeam") or {}).get("name"),
                    "home_score": (m.get("score") or {}).get("fullTime", {}).get("home"),
                    "away_score": (m.get("score") or {}).get("fullTime", {}).get("away"),
                    "status": m.get("status"),
                    "venue": m.get("venue"),
                },
            )
            for m in raw_matches
        ]
        return ProviderResult(
            success=True,
            data=mapped,
            provider=self.provider_name,
            data_quality="ok" if mapped else "empty",
            meta={"raw_count": len(raw_matches)},
        )

    def get_match_detail(self, provider_match_id: str) -> ProviderResult:
        if not self.is_configured():
            return self._not_configured()
        status, payload = self._request(f"/matches/{provider_match_id}")
        if status != 200 or not isinstance(payload, dict):
            return ProviderResult(
                success=False,
                data=None,
                error=f"http_{status}",
                provider=self.provider_name,
                data_quality="empty",
            )
        m = payload
        mapped = map_fixture(
            self.provider_name,
            {
                "id": m.get("id"),
                "match_date": (m.get("utcDate") or "")[:10],
                "kickoff_time": m.get("utcDate"),
                "home_team": (m.get("homeTeam") or {}).get("name"),
                "away_team": (m.get("awayTeam") or {}).get("name"),
                "home_score": (m.get("score") or {}).get("fullTime", {}).get("home"),
                "away_score": (m.get("score") or {}).get("fullTime", {}).get("away"),
                "status": m.get("status"),
            },
        )
        return ProviderResult(
            success=True,
            data=mapped,
            provider=self.provider_name,
            data_quality="ok",
        )

    # ----- unsupported -----
    def get_injuries(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_lineups(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_odds(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()

    def get_xg(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()


def _code_map(name: str) -> str:
    n = (name or "").strip().lower()
    return {
        "premier league": "PL",
        "la liga": "PD",
        "serie a": "SA",
        "bundesliga": "BL1",
        "ligue 1": "FL1",
        "eredivisie": "DED",
        "primeira liga": "PPL",
        "championship": "ELC",
    }.get(n, "")
