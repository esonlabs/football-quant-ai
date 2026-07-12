"""OddsPapi provider for free-tier Bet365-style aggregated odds.

The provider is optional and only runs when `ODDSPAPI_KEY` is set. It
uses the public REST shape described by OddsPapi's documentation/blog:
fixtures are queried first, then odds are fetched per fixture.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .base_provider import BaseFootballProvider, ProviderResult, env_int, env_str
from .provider_mapper import map_live_odds
from .provider_rate_limit import cached_call


class OddsPapiProvider(BaseFootballProvider):
    provider_name = "oddspapi"
    is_paid = False
    capabilities = ("odds",)

    def __init__(self) -> None:
        super().__init__()
        self._api_key = env_str("ODDSPAPI_KEY")
        self._base_url = env_str("ODDSPAPI_BASE_URL", "https://api.oddspapi.io/v4")
        self._max_fixtures = env_int("ODDSPAPI_MAX_FIXTURES", 12)
        wanted = env_str("ODDSPAPI_BOOKMAKERS", "bet365,williamhill,pinnacle,singbet")
        self._wanted = {x.strip().lower() for x in wanted.split(",") if x.strip()}

    def is_configured(self) -> bool:
        return bool(self._api_key)

    @cached_call(endpoint="odds", cost_estimate=0.0)
    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        fixtures = []
        if provider_match_id:
            fixtures = [{"fixtureId": provider_match_id}]
        else:
            fixtures = self._fetch_fixtures(date=date)
        if not fixtures:
            return ProviderResult(success=True, data=[], provider=self.provider_name, data_quality="empty")

        rows: list[dict[str, Any]] = []
        for fixture in fixtures[: self._max_fixtures]:
            fixture_id = str(fixture.get("fixtureId") or fixture.get("id") or "")
            if not fixture_id:
                continue
            status, payload = self._request("/odds", {"fixtureId": fixture_id})
            if status != 200 or not isinstance(payload, dict):
                continue
            rows.extend(self._parse_odds_payload(payload, fixture, competition=competition, date=date))
        return ProviderResult(
            success=True,
            data=rows,
            provider=self.provider_name,
            data_quality="ok" if rows else "empty",
        )

    def _fetch_fixtures(self, *, date: Optional[str]) -> list[dict[str, Any]]:
        if date:
            start = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        else:
            start = datetime.now(timezone.utc)
        end = start + timedelta(days=1)
        params = {
            "sportId": 10,
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        status, payload = self._request("/fixtures", params)
        if status != 200 or not isinstance(payload, list):
            return []
        return [f for f in payload if isinstance(f, dict) and f.get("hasOdds")]

    def _parse_odds_payload(
        self,
        payload: dict[str, Any],
        fixture: dict[str, Any],
        *,
        competition: Optional[str],
        date: Optional[str],
    ) -> list[dict[str, Any]]:
        fixture_id = str(payload.get("fixtureId") or fixture.get("fixtureId") or "")
        home_team, away_team = _participant_names(payload, fixture)
        match_date = (str(payload.get("startTime") or fixture.get("startTime") or date or "")[:10] or date)
        out: list[dict[str, Any]] = []
        bookmakers = payload.get("bookmakerOdds") or {}
        if not isinstance(bookmakers, dict):
            return out
        for slug, book in bookmakers.items():
            slug_l = str(slug).lower()
            if self._wanted and slug_l not in self._wanted:
                continue
            markets = (book or {}).get("markets") or {}
            market = markets.get("101") if isinstance(markets, dict) else None
            prices = _extract_market_101(market)
            if not prices:
                continue
            out.append(map_live_odds(
                self.provider_name,
                {
                    "match_id": fixture_id,
                    "competition": competition,
                    "season": match_date[:4] if match_date else None,
                    "match_date": match_date,
                    "home_team": home_team,
                    "away_team": away_team,
                    "bookmaker": (book or {}).get("bookmakerName") or _pretty_bookmaker(slug_l),
                    "market_type": "1x2",
                    "home_odds": prices["home"],
                    "draw_odds": prices["draw"],
                    "away_odds": prices["away"],
                    "timestamp": payload.get("lastUpdate") or payload.get("updatedAt"),
                    "source": self.provider_name,
                },
            ))
        return out

    def _request(self, path: str, params: dict[str, Any]) -> tuple[int, Any]:
        merged = {"apiKey": self._api_key, **params}
        url = f"{self._base_url.rstrip('/')}{path}?{urllib.parse.urlencode(merged)}"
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


def _extract_market_101(market: Any) -> Optional[dict[str, float]]:
    if not isinstance(market, dict):
        return None
    outcomes = market.get("outcomes") or {}
    try:
        return {
            "home": float(outcomes["101"]["players"]["0"]["price"]),
            "draw": float(outcomes["102"]["players"]["0"]["price"]),
            "away": float(outcomes["103"]["players"]["0"]["price"]),
        }
    except (KeyError, TypeError, ValueError):
        return None


def _participant_names(payload: dict[str, Any], fixture: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
    home = payload.get("homeTeam") or fixture.get("homeTeam") or payload.get("home")
    away = payload.get("awayTeam") or fixture.get("awayTeam") or payload.get("away")
    if isinstance(home, dict):
        home = home.get("name") or home.get("participantName")
    if isinstance(away, dict):
        away = away.get("name") or away.get("participantName")
    return (str(home) if home else None, str(away) if away else None)


def _pretty_bookmaker(slug: str) -> str:
    return {
        "bet365": "Bet365",
        "williamhill": "William Hill",
        "pinnacle": "Pinnacle",
        "singbet": "Singbet",
    }.get(slug, slug)
