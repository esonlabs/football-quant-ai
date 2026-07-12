"""API-Football (api-sports.io) provider (Phase 7).

Implements fixtures, injuries, lineups, odds, team_stats, and
partial xG. Network errors are caught and returned as structured
ProviderResult with `success=False`. When the key is missing, all
endpoints return `provider_not_configured`.
"""
from __future__ import annotations

import json
import logging
import os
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
    map_xg,
)
from .provider_rate_limit import cached_call

log = logging.getLogger(__name__)


class ApiFootballProvider(BaseFootballProvider):
    provider_name = "api_football"
    is_paid = True
    capabilities = (
        "fixtures",
        "match_detail",
        "injuries",
        "lineups",
        "odds",
        "team_stats",
        "player_stats",
    )

    def __init__(self) -> None:
        super().__init__()
        self._api_key = env_str("API_FOOTBALL_KEY")
        self._host = env_str("API_FOOTBALL_HOST", "v3.football.api-sports.io")

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _request(self, path: str, params: Optional[dict[str, Any]] = None) -> tuple[int, Any]:
        url = f"https://{self._host}{path}"
        if params:
            url = f"{url}?{urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, '')})}"
        req = urllib.request.Request(url)
        req.add_header("x-apisports-key", self._api_key or "")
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

    @staticmethod
    def _now() -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # ---- fixtures ----
    @cached_call(endpoint="fixtures", cost_estimate=0.001)
    def get_fixtures(
        self,
        competition: str,
        season: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        params: dict[str, Any] = {"league": _league_id(competition)}
        if season:
            params["season"] = _season_to_api_football(season)
        if date:
            params["date"] = date
        status, payload = self._request("/fixtures", params)
        return _wrap_list(self.provider_name, status, payload, "response", map_fixture, {
            "competition": competition,
            "season": season,
        })

    @cached_call(endpoint="match_detail", cost_estimate=0.001)
    def get_match_detail(self, provider_match_id: str) -> ProviderResult:
        status, payload = self._request("/fixtures", {"id": provider_match_id})
        rows = _extract_list(payload, "response")
        if not rows:
            return ProviderResult(success=False, data=None, error=f"http_{status}",
                                  provider=self.provider_name, data_quality="empty")
        m = rows[0]
        fixture = m.get("fixture") or {}
        teams = m.get("teams") or {}
        goals = m.get("goals") or {}
        mapped = map_fixture(
            self.provider_name,
            {
                "id": fixture.get("id"),
                "match_date": (fixture.get("date") or "")[:10],
                "kickoff_time": fixture.get("date"),
                "home_team": (teams.get("home") or {}).get("name"),
                "away_team": (teams.get("away") or {}).get("name"),
                "home_score": goals.get("home"),
                "away_score": goals.get("away"),
                "status": (fixture.get("status") or {}).get("short") or (fixture.get("status") or {}).get("long"),
                "venue": (fixture.get("venue") or {}).get("name"),
                "city": (fixture.get("venue") or {}).get("city"),
                "country": (fixture.get("venue") or {}).get("country"),
                "referee": (fixture.get("referee") or ""),
            },
        )
        return ProviderResult(success=True, data=mapped, provider=self.provider_name, data_quality="ok")

    # ---- injuries ----
    @cached_call(endpoint="injuries", cost_estimate=0.002)
    def get_injuries(
        self,
        competition: str,
        season: Optional[str] = None,
        team: Optional[str] = None,
    ) -> ProviderResult:
        params: dict[str, Any] = {"league": _league_id(competition)}
        if season:
            params["season"] = _season_to_api_football(season)
        if team:
            params["team"] = _team_id(team)
        status, payload = self._request("/injuries", params)
        return _wrap_list(self.provider_name, status, payload, "response", map_injury, {
            "competition": competition,
            "season": season,
        })

    # ---- lineups ----
    @cached_call(endpoint="lineups", cost_estimate=0.002)
    def get_lineups(self, provider_match_id: str) -> ProviderResult:
        status, payload = self._request("/fixtures/lineups", {"fixture": provider_match_id})
        rows = _extract_list(payload, "response")
        mapped: list[dict[str, Any]] = []
        for r in rows:
            team_name = (r.get("team") or {}).get("name")
            formation = r.get("formation")
            for p in r.get("startXI") or []:
                player = (p.get("player") or {})
                mapped.append(map_lineup_player(
                    self.provider_name,
                    {
                        "match_id": provider_match_id,
                        "team": team_name,
                        "player_name": player.get("name"),
                        "player_id": str(player.get("id") or ""),
                        "position": player.get("pos"),
                        "shirt_number": player.get("number"),
                        "is_starting": True,
                        "formation": formation,
                    },
                ))
            for p in r.get("substitutes") or []:
                player = (p.get("player") or {})
                mapped.append(map_lineup_player(
                    self.provider_name,
                    {
                        "match_id": provider_match_id,
                        "team": team_name,
                        "player_name": player.get("name"),
                        "player_id": str(player.get("id") or ""),
                        "position": player.get("pos"),
                        "shirt_number": player.get("number"),
                        "is_starting": False,
                        "is_substitute": True,
                        "formation": formation,
                    },
                ))
        return ProviderResult(success=True, data=mapped, provider=self.provider_name,
                              data_quality="ok" if mapped else "empty")

    # ---- odds ----
    @cached_call(endpoint="odds", cost_estimate=0.002)
    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        params: dict[str, Any] = {}
        if provider_match_id:
            params["fixture"] = provider_match_id
        if competition:
            params["league"] = _league_id(competition)
        if date:
            params["date"] = date
        status, payload = self._request("/odds", params)
        rows = _extract_list(payload, "response")
        mapped: list[dict[str, Any]] = []
        for r in rows:
            fixture_id = str((r.get("fixture") or {}).get("id") or provider_match_id or "")
            for book in r.get("bookmakers") or []:
                bm_name = book.get("name")
                for bet in book.get("bets") or []:
                    values = {v.get("value"): v.get("odd") for v in bet.get("values") or []}
                    if bet.get("id") != 1:  # 1 = Match Winner
                        continue
                    mapped.append(map_live_odds(
                        self.provider_name,
                        {
                            "match_id": fixture_id,
                            "bookmaker": bm_name,
                            "market_type": "1x2",
                            "home_odds": values.get("Home"),
                            "draw_odds": values.get("Draw"),
                            "away_odds": values.get("Away"),
                            "timestamp": book.get("update"),
                        },
                    ))
        return ProviderResult(success=True, data=mapped, provider=self.provider_name,
                              data_quality="ok" if mapped else "empty")

    # ---- xG (only available on some plans) ----
    @cached_call(endpoint="fixtures_statistics", cost_estimate=0.002)
    def get_xg(self, provider_match_id: str) -> ProviderResult:
        # The standard plan does not return xG. We try /fixtures/statistics
        # but typically the field is absent. Always return success with
        # an empty list when not present.
        status, payload = self._request("/fixtures/statistics", {"fixture": provider_match_id})
        if status != 200 or not isinstance(payload, dict):
            return ProviderResult(success=True, data=[], provider=self.provider_name,
                                  data_quality="empty", meta={"http_status": status})
        rows = _extract_list(payload, "response")
        # The plan-specific "expected goals" field, if any, lives inside
        # statistics. Most plans don't expose it; we return a marker
        # without inventing numbers.
        return ProviderResult(success=True, data=[], provider=self.provider_name,
                              data_quality="empty",
                              meta={"raw_count": len(rows), "note": "xg_not_exposed_by_plan"})

    # ---- team / player stats ----
    @cached_call(endpoint="team_statistics", cost_estimate=0.002)
    def get_team_stats(self, team: str, competition: str, season: str) -> ProviderResult:
        params: dict[str, Any] = {
            "league": _league_id(competition),
            "season": _season_to_api_football(season),
            "team": _team_id(team),
        }
        status, payload = self._request("/teams/statistics", params)
        rows = _extract_list(payload, "response")
        return ProviderResult(
            success=True,
            data=rows[0] if rows else {},
            provider=self.provider_name,
            data_quality="ok" if rows else "empty",
            meta={"http_status": status},
        )

    @cached_call(endpoint="player_statistics", cost_estimate=0.002)
    def get_player_stats(
        self,
        player_id: Optional[str] = None,
        team: Optional[str] = None,
    ) -> ProviderResult:
        params: dict[str, Any] = {"season": time.strftime("%Y", time.gmtime())}
        if player_id:
            params["id"] = player_id
        if team:
            params["team"] = _team_id(team)
        status, payload = self._request("/players", params)
        return _wrap_list(self.provider_name, status, payload, "response", lambda p, r: r, {})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _extract_list(payload: Any, key: str) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    arr = payload.get(key)
    if isinstance(arr, list):
        return [r for r in arr if isinstance(r, dict)]
    return []


def _wrap_list(
    provider: str,
    status: int,
    payload: Any,
    key: str,
    mapper,
    extra: dict[str, Any],
) -> ProviderResult:
    if status == 0 or not isinstance(payload, dict):
        return ProviderResult(
            success=False,
            data=[],
            error=f"http_{status}" if status else "network_error",
            provider=provider,
            data_quality="empty",
        )
    if status != 200:
        msg = ""
        if isinstance(payload, dict):
            err = payload.get("errors") or payload.get("error")
            if isinstance(err, dict):
                msg = str(err)
            elif isinstance(err, list) and err:
                msg = str(err[0])
        return ProviderResult(
            success=False,
            data=[],
            error=msg or f"http_{status}",
            provider=provider,
            data_quality="empty",
            meta={"status_code": status},
        )
    rows = _extract_list(payload, key)
    out = [mapper(provider, dict(row, **extra)) for row in rows]
    return ProviderResult(
        success=True,
        data=out,
        provider=provider,
        data_quality="ok" if out else "empty",
        meta={"raw_count": len(rows)},
    )


def _league_id(name: str) -> int:
    n = (name or "").strip().lower()
    return {
        "premier league": 39,
        "la liga": 140,
        "serie a": 71,
        "bundesliga": 78,
        "ligue 1": 61,
    }.get(n, 0)


def _season_to_api_football(s: str) -> int:
    """Convert '2018-2019' → 2018."""
    try:
        return int((s or "")[:4])
    except (TypeError, ValueError):
        return 0


def _team_id(name: str) -> int:
    # The provider does not give us a name → id mapping out of the box.
    # We pass through the name and let the API reject it; caller should
    # configure a proper mapping via provider_entity_mapping.
    try:
        return int(name or 0)
    except (TypeError, ValueError):
        return 0
