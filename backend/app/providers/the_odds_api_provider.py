"""The Odds API provider.

Free tier: https://the-odds-api.com/ currently offers monthly credits.
This provider uses only the documented odds endpoint and returns empty
data when no API key is configured.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

from .base_provider import BaseFootballProvider, ProviderResult, env_str
from .provider_mapper import map_live_odds
from .provider_rate_limit import cached_call

log = logging.getLogger(__name__)


class TheOddsApiProvider(BaseFootballProvider):
    provider_name = "the_odds_api"
    is_paid = False
    capabilities = ("odds",)

    def __init__(self) -> None:
        super().__init__()
        self._api_key = env_str("THE_ODDS_API_KEY")
        self._base_url = env_str("THE_ODDS_API_BASE_URL", "https://api.the-odds-api.com/v4")
        self._regions = env_str("THE_ODDS_API_REGIONS", "uk,eu")
        self._bookmakers = env_str("THE_ODDS_API_BOOKMAKERS", "")

    def is_configured(self) -> bool:
        return bool(self._api_key)

    @cached_call(endpoint="odds", cost_estimate=0.0)
    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        sport_key = _sport_key(competition or "")
        if not sport_key:
            return ProviderResult(
                success=True,
                data=[],
                provider=self.provider_name,
                data_quality="empty",
                meta={"note": "competition_not_supported"},
            )
        params = {
            "apiKey": self._api_key,
            "regions": self._regions,
            "markets": "h2h",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        if self._bookmakers:
            params["bookmakers"] = self._bookmakers
        status, payload = self._request(f"/sports/{sport_key}/odds", params)
        if status != 200 or not isinstance(payload, list):
            return ProviderResult(
                success=False,
                data=[],
                error=f"http_{status}",
                provider=self.provider_name,
                data_quality="empty",
                meta={"payload": payload if isinstance(payload, dict) else None},
            )
        rows: list[dict[str, Any]] = []
        for event in payload:
            if not isinstance(event, dict):
                continue
            commence_time = str(event.get("commence_time") or "")
            match_date = commence_time[:10] or None
            if date and match_date != date:
                continue
            home_team = event.get("home_team")
            away_team = event.get("away_team")
            event_id = str(event.get("id") or "")
            if provider_match_id and provider_match_id != event_id:
                continue
            for bookmaker in event.get("bookmakers") or []:
                market = _find_market(bookmaker, "h2h")
                if not market:
                    continue
                odds = _extract_h2h_prices(market, home_team, away_team)
                if not odds:
                    continue
                rows.append(map_live_odds(
                    self.provider_name,
                    {
                        "match_id": event_id,
                        "competition": competition,
                        "season": match_date[:4] if match_date else None,
                        "match_date": match_date,
                        "home_team": home_team,
                        "away_team": away_team,
                        "bookmaker": bookmaker.get("title") or bookmaker.get("key"),
                        "market_type": "1x2",
                        "home_odds": odds["home"],
                        "draw_odds": odds["draw"],
                        "away_odds": odds["away"],
                        "timestamp": bookmaker.get("last_update"),
                        "source": self.provider_name,
                    },
                ))
        return ProviderResult(
            success=True,
            data=rows,
            provider=self.provider_name,
            data_quality="ok" if rows else "empty",
            meta={"raw_count": len(payload)},
        )

    def _request(self, path: str, params: dict[str, Any]) -> tuple[int, Any]:
        url = f"{self._base_url.rstrip('/')}{path}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
                text = resp.read().decode("utf-8", errors="ignore")
                return int(resp.status), json.loads(text)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {"error": body}
            return int(exc.code or 0), payload
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return 0, {"error": str(exc)}


def _sport_key(competition: str) -> str:
    n = (competition or "").strip().lower()
    return {
        "premier league": "soccer_epl",
        "la liga": "soccer_spain_la_liga",
        "serie a": "soccer_italy_serie_a",
        "bundesliga": "soccer_germany_bundesliga",
        "ligue 1": "soccer_france_ligue_one",
        "world cup": "soccer_fifa_world_cup",
    }.get(n, os.environ.get("THE_ODDS_API_DEFAULT_SPORT", ""))


def _find_market(bookmaker: dict[str, Any], key: str) -> Optional[dict[str, Any]]:
    for market in bookmaker.get("markets") or []:
        if market.get("key") == key:
            return market
    return None


def _extract_h2h_prices(
    market: dict[str, Any],
    home_team: Optional[str],
    away_team: Optional[str],
) -> Optional[dict[str, float]]:
    prices: dict[str, float] = {}
    for outcome in market.get("outcomes") or []:
        name = str(outcome.get("name") or "")
        price = outcome.get("price")
        try:
            f = float(price)
        except (TypeError, ValueError):
            continue
        if home_team and name.lower() == str(home_team).lower():
            prices["home"] = f
        elif away_team and name.lower() == str(away_team).lower():
            prices["away"] = f
        elif name.lower() == "draw":
            prices["draw"] = f
    if {"home", "draw", "away"}.issubset(prices):
        return prices
    return None
