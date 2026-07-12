"""SportMonks provider (Phase 7).

Thin wrapper around the SportMonks v3 football API. Implements the
subset of endpoints we care about; everything else returns
`capability_not_supported`.
"""
from __future__ import annotations

import json
import logging
import time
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
    map_injury,
    map_lineup_player,
    map_live_odds,
)
from .provider_rate_limit import cached_call

log = logging.getLogger(__name__)


class SportmonksProvider(BaseFootballProvider):
    provider_name = "sportmonks"
    is_paid = True
    capabilities = (
        "fixtures",
        "match_detail",
        "injuries",
        "lineups",
        "odds",
    )

    def __init__(self) -> None:
        super().__init__()
        self._api_key = env_str("SPORTMONKS_API_KEY")
        self._base_url = env_str(
            "SPORTMONKS_BASE_URL",
            "https://api.sportmonks.com/v3/football",
        ) or "https://api.sportmonks.com/v3/football"

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _request(self, path: str, params: Optional[dict[str, Any]] = None) -> tuple[int, Any]:
        qs: dict[str, Any] = {"api_token": self._api_key or ""}
        if params:
            qs.update(params)
        url = f"{self._base_url}{path}?{urllib.parse.urlencode({k: v for k, v in qs.items() if v not in (None, '')})}"
        req = urllib.request.Request(url)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
                body = resp.read().decode("utf-8", errors="ignore")
                try:
                    return int(resp.status), json.loads(body)
                except json.JSONDecodeError:
                    return int(resp.status), body
        except urllib.error.HTTPError as exc:
            return int(exc.code or 0), {"error": exc.read().decode("utf-8", errors="ignore")}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return 0, {"error": str(exc)}

    @cached_call(endpoint="fixtures", cost_estimate=0.001)
    def get_fixtures(
        self,
        competition: str,
        season: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        # SportMonks uses numeric league ids. We expose the friendly
        # mapping (mirroring API-Football) so the upstream code stays
        # provider-agnostic.
        league_id = _sportmonks_league_id(competition)
        if not league_id:
            return ProviderResult(success=False, data=[], error="competition_not_mapped",
                                  provider=self.provider_name, data_quality="empty")
        params: dict[str, Any] = {"per_page": 100, "page": 1, "include": "participants;league;scores"}
        if date:
            params["filters"] = f"startingAt:{date}"
        if season:
            params["filters"] = (params.get("filters", "") + f";seasons:{season}").strip(";")
        status, payload = self._request(f"/fixtures", params)
        rows = payload.get("data") if isinstance(payload, dict) else None
        if status != 200 or not isinstance(rows, list):
            return ProviderResult(success=False, data=[], error=f"http_{status}",
                                  provider=self.provider_name, data_quality="empty")
        mapped: list[dict[str, Any]] = []
        for r in rows:
            parts = {p.get("id"): p.get("name") for p in (r.get("participants") or [])}
            scores = {s.get("participant_id"): s.get("score", {}).get("goals") for s in (r.get("scores") or [])}
            mapped.append(map_fixture(
                self.provider_name,
                {
                    "id": r.get("id"),
                    "competition": competition,
                    "season": season,
                    "match_date": (r.get("starting_at") or "")[:10],
                    "kickoff_time": r.get("starting_at"),
                    "home_team": parts.get(_local_team_id(r, "home")),
                    "away_team": parts.get(_local_team_id(r, "away")),
                    "home_score": scores.get(_local_team_id(r, "home")),
                    "away_score": scores.get(_local_team_id(r, "away")),
                    "status": r.get("status"),
                },
            ))
        return ProviderResult(success=True, data=mapped, provider=self.provider_name,
                              data_quality="ok" if mapped else "empty")

    @cached_call(endpoint="match_detail", cost_estimate=0.001)
    def get_match_detail(self, provider_match_id: str) -> ProviderResult:
        status, payload = self._request(f"/fixtures/{provider_match_id}", {"include": "participants;scores"})
        if status != 200 or not isinstance(payload, dict):
            return ProviderResult(success=False, data=None, error=f"http_{status}",
                                  provider=self.provider_name, data_quality="empty")
        r = payload.get("data") or {}
        parts = {p.get("id"): p.get("name") for p in (r.get("participants") or [])}
        return ProviderResult(
            success=True,
            data=map_fixture(
                self.provider_name,
                {
                    "id": r.get("id"),
                    "match_date": (r.get("starting_at") or "")[:10],
                    "home_team": parts.get(_local_team_id(r, "home")),
                    "away_team": parts.get(_local_team_id(r, "away")),
                    "status": r.get("status"),
                },
            ),
            provider=self.provider_name,
            data_quality="ok",
        )

    @cached_call(endpoint="injuries", cost_estimate=0.002)
    def get_injuries(
        self,
        competition: str,
        season: Optional[str] = None,
        team: Optional[str] = None,
    ) -> ProviderResult:
        league_id = _sportmonks_league_id(competition)
        if not league_id:
            return ProviderResult(success=False, data=[], error="competition_not_mapped",
                                  provider=self.provider_name, data_quality="empty")
        status, payload = self._request(f"/injuries", {"filters": f"leagueId:{league_id}", "per_page": 100})
        rows = payload.get("data") if isinstance(payload, dict) else None
        if status != 200 or not isinstance(rows, list):
            return ProviderResult(success=False, data=[], error=f"http_{status}",
                                  provider=self.provider_name, data_quality="empty")
        mapped = [
            map_injury(self.provider_name, {
                "id": r.get("id"),
                "team": (r.get("team") or {}).get("name"),
                "player_name": ((r.get("player") or {}).get("display_name") or (r.get("player") or {}).get("common_name")),
                "injury_reason": r.get("reason"),
                "status": (r.get("type") or "").lower() or "unknown",
                "season": season,
                "competition": competition,
            })
            for r in rows
        ]
        return ProviderResult(success=True, data=mapped, provider=self.provider_name,
                              data_quality="ok" if mapped else "empty")

    @cached_call(endpoint="lineups", cost_estimate=0.002)
    def get_lineups(self, provider_match_id: str) -> ProviderResult:
        status, payload = self._request(f"/fixtures/{provider_match_id}/lineups", {"include": "player"})
        rows = (payload or {}).get("data") if isinstance(payload, dict) else None
        if status != 200 or not isinstance(rows, list):
            return ProviderResult(success=False, data=[], error=f"http_{status}",
                                  provider=self.provider_name, data_quality="empty")
        mapped: list[dict[str, Any]] = []
        for entry in rows:
            team = (entry.get("team") or {}).get("name")
            formation = entry.get("formation")
            for p in entry.get("starters") or []:
                player = p.get("player") or {}
                mapped.append(map_lineup_player(self.provider_name, {
                    "match_id": provider_match_id,
                    "team": team,
                    "player_name": player.get("display_name") or player.get("common_name"),
                    "player_id": str(player.get("id") or ""),
                    "position": p.get("position"),
                    "shirt_number": p.get("jersey_number"),
                    "is_starting": True,
                    "formation": formation,
                }))
            for p in entry.get("subs") or []:
                player = p.get("player") or {}
                mapped.append(map_lineup_player(self.provider_name, {
                    "match_id": provider_match_id,
                    "team": team,
                    "player_name": player.get("display_name") or player.get("common_name"),
                    "player_id": str(player.get("id") or ""),
                    "position": p.get("position"),
                    "shirt_number": p.get("jersey_number"),
                    "is_starting": False,
                    "is_substitute": True,
                    "formation": formation,
                }))
        return ProviderResult(success=True, data=mapped, provider=self.provider_name,
                              data_quality="ok" if mapped else "empty")

    @cached_call(endpoint="odds", cost_estimate=0.002)
    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        if not provider_match_id:
            return ProviderResult(success=False, data=[], error="match_id_required",
                                  provider=self.provider_name, data_quality="empty")
        status, payload = self._request(f"/fixtures/{provider_match_id}/odds", {"include": "bookmaker"})
        rows = (payload or {}).get("data") if isinstance(payload, dict) else None
        if status != 200 or not isinstance(rows, list):
            return ProviderResult(success=False, data=[], error=f"http_{status}",
                                  provider=self.provider_name, data_quality="empty")
        mapped: list[dict[str, Any]] = []
        for r in rows:
            for o in r.get("odds") or []:
                if o.get("market_description") not in ("Match Winner", "1X2", "Full Time Result"):
                    continue
                bm = (r.get("bookmaker") or {}).get("name")
                values = {v.get("label"): v.get("value") for v in o.get("values", [])}
                mapped.append(map_live_odds(self.provider_name, {
                    "match_id": provider_match_id,
                    "bookmaker": bm,
                    "market_type": "1x2",
                    "home_odds": values.get("Home"),
                    "draw_odds": values.get("Draw"),
                    "away_odds": values.get("Away"),
                    "timestamp": o.get("last_update"),
                }))
        return ProviderResult(success=True, data=mapped, provider=self.provider_name,
                              data_quality="ok" if mapped else "empty")

    def get_xg(self, *args: Any, **kwargs: Any) -> ProviderResult:
        return self._not_supported()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _sportmonks_league_id(name: str) -> int:
    n = (name or "").strip().lower()
    return {
        "premier league": 8,
        "la liga": 564,
        "serie a": 384,
        "bundesliga": 82,
        "ligue 1": 301,
    }.get(n, 0)


def _local_team_id(fixture: dict[str, Any], side: str) -> int:
    for p in fixture.get("participants") or []:
        meta = p.get("meta") or {}
        if (meta.get("location") or "").lower() == side:
            return int(p.get("id") or 0)
    return 0
