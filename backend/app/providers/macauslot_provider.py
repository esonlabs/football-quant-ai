"""MacauSlot provider (Phase 7/8).

Scrapes live match odds from MacauSlot, solving the Aliyun WAF cookie challenge,
and maps Traditional Cantonese team names to English database names.
"""
from __future__ import annotations

import logging
import re
import time
import requests
from typing import Any, Optional

from .base_provider import BaseFootballProvider, ProviderResult
from .provider_mapper import map_fixture, map_live_odds
from ..enrichment import enrichment_storage

log = logging.getLogger(__name__)


class MacauSlotProvider(BaseFootballProvider):
    provider_name = "macauslot"
    is_paid = False
    capabilities = ("fixtures", "odds")

    LEAGUE_MAP = {
        "FIFA World Cup": "World Cup",
        "English Premier League": "Premier League",
        "Premier League": "Premier League",
        "Spanish Primera Division": "La Liga",
        "Spain Primera Division": "La Liga",
        "La Liga": "La Liga",
        "Italian Serie A": "Serie A",
        "Italy Serie A": "Serie A",
        "Serie A": "Serie A",
        "German Bundesliga": "Bundesliga",
        "Germany Bundesliga": "Bundesliga",
        "Bundesliga": "Bundesliga",
        "French Ligue 1": "Ligue 1",
        "France Ligue 1": "Ligue 1",
        "Ligue 1": "Ligue 1",
    }

    MACAU_TEAM_MAP = {
        # Premier League (England)
        "阿仙奴": "Arsenal",
        "阿士東維拉": "Aston Villa",
        "阿斯頓維拉": "Aston Villa",
        "般利茅夫": "Bournemouth",
        "般尼茅夫": "Bournemouth",
        "伯恩茅斯": "Bournemouth",
        "賓福特": "Brentford",
        "布倫特福德": "Brentford",
        "白禮頓": "Brighton",
        "布萊頓": "Brighton",
        "般尼": "Burnley",
        "伯恩利": "Burnley",
        "車路士": "Chelsea",
        "切爾西": "Chelsea",
        "水晶宮": "Crystal Palace",
        "愛華頓": "Everton",
        "埃弗頓": "Everton",
        "富咸": "Fulham",
        "富勒姆": "Fulham",
        "利物浦": "Liverpool",
        "盧頓": "Luton",
        "魯頓": "Luton",
        "曼城": "Man City",
        "曼徹斯特城": "Man City",
        "曼聯": "Manchester United",
        "曼徹斯特聯": "Manchester United",
        "紐卡素": "Newcastle United",
        "紐卡斯爾聯": "Newcastle United",
        "諾定咸森林": "Nottingham Forest",
        "諾丁漢森林": "Nottingham Forest",
        "錫菲聯": "Sheffield United",
        "謝菲爾德聯": "Sheffield United",
        "熱刺": "Tottenham Hotspur",
        "托特納姆熱刺": "Tottenham Hotspur",
        "韋斯咸": "West Ham United",
        "西漢姆聯": "West Ham United",
        "狼隊": "Wolverhampton Wanderers",
        "伍爾弗漢普頓流浪": "Wolverhampton Wanderers",
        
        # La Liga (Spain)
        "艾拉維斯": "Alaves",
        "阿拉維斯": "Alaves",
        "艾美利亞": "Almeria",
        "阿爾梅里亞": "Almeria",
        "畢爾包": "Athletic Club",
        "畢爾巴鄂競技": "Athletic Club",
        "馬德里體育會": "Atletico Madrid",
        "馬德里競技": "Atletico Madrid",
        "馬競": "Atletico Madrid",
        "巴塞隆拿": "Barcelona",
        "巴塞羅那": "Barcelona",
        "巴薩": "Barcelona",
        "貝迪斯": "Betis",
        "皇家貝蒂斯": "Betis",
        "加迪斯": "Cadiz",
        "加地斯": "Cadiz",
        "切爾達": "Celta",
        "維戈塞爾塔": "Celta",
        "基達菲": "Getafe",
        "赫塔費": "Getafe",
        "赫羅納": "Girona",
        "基羅納": "Girona",
        "吉羅納": "Girona",
        "格蘭納達": "Granada",
        "格拉納達": "Granada",
        "拉斯彭馬斯": "Las Palmas",
        "拉斯帕爾馬斯": "Las Palmas",
        "馬略卡": "Mallorca",
        "奧沙辛拿": "Osasuna",
        "奧薩蘇納": "Osasuna",
        "華歷簡奴": "Rayo Vallecano",
        "巴列卡諾": "Rayo Vallecano",
        "皇家馬德里": "Real Madrid",
        "皇馬": "Real Madrid",
        "皇家蘇斯達": "Sociedad",
        "皇家社會": "Sociedad",
        "西維爾": "Sevilla",
        "塞維利亞": "Sevilla",
        "華倫西亞": "Valencia",
        "巴倫西亞": "Valencia",
        "維拉利爾": "Villarreal",
        "比亞雷亞爾": "Villarreal",
        
        # Serie A (Italy)
        "阿特蘭大": "Atalanta",
        "亞特蘭大": "Atalanta",
        "博洛尼亞": "Bologna",
        "波隆那": "Bologna",
        "卡利亞里": "Cagliari",
        "安波里": "Empoli",
        "恩波利": "Empoli",
        "費倫天拿": "Fiorentina",
        "佛羅倫薩": "Fiorentina",
        "熱拿亞": "Genoa",
        "熱那亞": "Genoa",
        "國際米蘭": "Inter Milan",
        "國米": "Inter Milan",
        "祖雲達斯": "Juventus",
        "尤文圖斯": "Juventus",
        "尤文": "Juventus",
        "拉素": "Lazio",
        "拉齊奧": "Lazio",
        "萊切": "Lecce",
        "AC米蘭": "AC Milan",
        "蒙沙": "Monza",
        "蒙扎": "Monza",
        "拿玻里": "Napoli",
        "那不勒斯": "Napoli",
        "羅馬": "Roma",
        "沙蘭力坦拿": "Salernitana",
        "薩勒尼塔納": "Salernitana",
        "桑普多利亞": "Sampdoria",
        "薩斯索羅": "Sassuolo",
        "薩索羅": "Sassuolo",
        "拖連奴": "Torino",
        "都靈": "Torino",
        "烏甸尼斯": "Udinese",
        "烏迪內斯": "Udinese",
        "維羅納": "Hellas Verona",
        "赫拉斯維羅納": "Hellas Verona",
        
        # Bundesliga (Germany)
        "奧格斯堡": "Augsburg",
        "利華古遜": "Bayer Leverkusen",
        "勒沃庫森": "Bayer Leverkusen",
        "拜仁慕尼黑": "Bayern Munich",
        "拜仁": "Bayern Munich",
        "波琴": "Bochum",
        "波鴻": "Bochum",
        "達姆斯達特": "Darmstadt",
        "達姆施塔特": "Darmstadt",
        "多蒙特": "Borussia Dortmund",
        "多特蒙德": "Borussia Dortmund",
        "多特": "Borussia Dortmund",
        "法蘭克福": "Ein Frankfurt",
        "弗賴堡": "Freiburg",
        "海登咸": "Heidenheim",
        "海登海姆": "Heidenheim",
        "賀芬咸": "Hoffenheim",
        "霍芬海姆": "Hoffenheim",
        "科隆": "FC Koln",
        "萊比錫": "RB Leipzig",
        "RB萊比錫": "RB Leipzig",
        "緬恩斯": "Mainz",
        "美因茨": "Mainz",
        "慕遜加柏": "Borussia Monchengladbach",
        "門興格拉德巴赫": "Borussia Monchengladbach",
        "史特加": "VfB Stuttgart",
        "斯圖加特": "VfB Stuttgart",
        "柏林聯": "Union Berlin",
        "柏林聯合": "Union Berlin",
        "雲達不萊梅": "Werder Bremen",
        "禾夫斯堡": "VfL Wolfsburg",
        "沃爾夫斯堡": "VfL Wolfsburg",
        
        # Ligue 1 (France)
        "比斯特": "Brest",
        "布雷斯特": "Brest",
        "克萊蒙特": "Clermont",
        "克萊蒙": "Clermont",
        "勒哈費爾": "Le Havre",
        "勒阿弗爾": "Le Havre",
        "朗斯": "Lens",
        "里爾": "Lille",
        "洛里昂": "Lorient",
        "梅斯": "Metz",
        "摩納哥": "AS Monaco",
        "蒙彼利埃": "Montpellier",
        "南特": "Nantes",
        "尼斯": "OGC Nice",
        "馬賽": "Olympique Marseille",
        "里昂": "Olympique Lyonnais",
        "巴黎聖日耳門": "Paris Saint-Germain",
        "巴黎聖日耳曼": "Paris Saint-Germain",
        "巴黎": "Paris Saint-Germain",
        "蘭斯": "Reims",
        "雷恩": "Rennes",
        "斯特拉斯堡": "Strasbourg",
        "圖盧茲": "Toulouse",
        
        # World Cup National Teams
        "阿根廷": "Argentina",
        "巴西": "Brazil",
        "法國": "France",
        "德國": "Germany",
        "英格蘭": "England",
        "西班牙": "Spain",
        "荷蘭": "Netherlands",
        "葡萄牙": "Portugal",
        "克羅地亞": "Croatia",
        "比利時": "Belgium",
        "烏拉圭": "Uruguay",
        "墨西哥": "Mexico",
        "美國": "United States",
        "日本": "Japan",
        "南韓": "South Korea",
        "韓國": "South Korea",
        "塞內加爾": "Senegal",
        "摩洛哥": "Morocco",
        "瑞士": "Switzerland",
        "波蘭": "Poland",
        "塞爾維亞": "Serbia",
        "丹麥": "Denmark",
        "突尼西亞": "Tunisia",
        "突尼斯": "Tunisia",
        "喀麥隆": "Cameroon",
        "加拿大": "Canada",
        "厄瓜多爾": "Ecuador",
        "沙特阿拉伯": "Saudi Arabia",
        "伊朗": "Iran",
        "澳洲": "Australia",
        "澳大利亞": "Australia",
        "哥斯達黎加": "Costa Rica",
        "威爾斯": "Wales",
        "威爾士": "Wales",
        "加納": "Ghana",
        "卡塔爾": "Qatar"
    }

    def __init__(self) -> None:
        super().__init__()
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Origin": "https://www.macauslot.com"
        })
        self._cookies_initialized = False

    def is_configured(self) -> bool:
        return True

    def _ensure_cookies(self) -> None:
        if self._cookies_initialized:
            return
        try:
            log.info("Initializing MacauSlot WAF cookies...")
            resp = self._session.get("https://www.macauslot.com/cn/index.html", timeout=15)
            html = resp.text
            if "acw_sc__v2" in html or "aliyunwaf" in html:
                arg1_match = re.search(r"var\s+arg1\s*=\s*'([^']+)'", html)
                if arg1_match:
                    arg1 = arg1_match.group(1)
                    key = "3000176000856006061501533003690027800375"
                    cookie_val = self._hex_xor(self._unsbox(arg1), key)
                    self._session.cookies.set("acw_sc__v2", cookie_val, domain="www.macauslot.com")
                    log.info("MacauSlot WAF challenge solved. Cookie set.")
            self._cookies_initialized = True
        except Exception as e:
            log.warning("Failed to initialize MacauSlot WAF cookies: %s", e)

    def _unsbox(self, arg1: str) -> str:
        box = [0xf,0x23,0x1d,0x18,0x21,0x10,0x1,0x26,0xa,0x9,0x13,0x1f,0x28,0x1b,0x16,0x17,0x19,0xd,0x6,0xb,0x27,0x12,0x14,0x8,0xe,0x15,0x20,0x1a,0x2,0x1e,0x7,0x4,0x11,0x5,0x3,0x1c,0x22,0x25,0xc,0x24]
        res = ""
        for idx in box:
            res += arg1[idx - 1]
        return res

    def _hex_xor(self, s1: str, s2: str) -> str:
        res = ""
        for i in range(0, min(len(s1), len(s2)), 2):
            b1 = int(s1[i:i+2], 16)
            b2 = int(s2[i:i+2], 16)
            res += "{:02x}".format(b1 ^ b2)
        return res

    def _translate_team_name(self, name: str) -> str:
        if not name:
            return ""
        name = name.strip()
        # 1) Direct lookup in Cantonese map
        if name in self.MACAU_TEAM_MAP:
            return self.MACAU_TEAM_MAP[name]
            
        # 2) Traditional to Simplified translation
        trad_chars = "國蘭車熱馬體會羅納烏麥魯薩爾維亞倫圖蘇錫菲萊比愛華頓聯城聖日耳門奧達莊傑連賓謝歷簡雲甸賽圖盧茲"
        simp_chars = "国兰车热马体会罗纳乌麦鲁萨尔维亚伦图苏锡菲莱比爱华顿联城圣日耳门奥达庄杰连宾谢历简云甸赛图卢兹"
        char_map = str.maketrans(trad_chars, simp_chars)
        simp_name = name.translate(char_map)
        
        # 3) Normalize and check aliases
        from ..utils.team_normalizer import normalize_team_name
        norm = normalize_team_name(simp_name)
        if norm:
            return norm
        return simp_name

    def _fetch_data(self) -> Optional[tuple[dict[str, Any], dict[str, Any]]]:
        self._ensure_cookies()
        nocache = int(time.time() * 1000)
        event_url = f"https://www.macauslot.com/soccer/json/realtime/threeinone_event_cn_fb.json?nocache={nocache}"
        odds_url = f"https://www.macauslot.com/soccer/json/realtime/threeinone_odds_cn_fb.json?nocache={nocache}"
        
        try:
            # Try POST first as observed in MacauSlot javascript
            ev_resp = self._session.post(event_url, timeout=15)
            if ev_resp.status_code != 200:
                ev_resp = self._session.get(event_url, timeout=15)
                
            odds_resp = self._session.post(odds_url, timeout=15)
            if odds_resp.status_code != 200:
                odds_resp = self._session.get(odds_url, timeout=15)
                
            if ev_resp.status_code == 200 and odds_resp.status_code == 200:
                return ev_resp.json(), odds_resp.json()
            else:
                log.warning("Failed to fetch MacauSlot data: events_status=%s, odds_status=%s", 
                            ev_resp.status_code, odds_resp.status_code)
                return None
        except Exception as e:
            log.warning("Exception fetching MacauSlot data: %s", e)
            return None

    def get_fixtures(
        self,
        competition: str,
        season: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        data = self._fetch_data()
        if not data:
            return ProviderResult(success=False, data=[], error="fetch_failed",
                                  provider=self.provider_name, data_quality="empty")
        events_json, odds_json = data
        
        # Map competition to MacauSlot league
        mapped_comp = self.LEAGUE_MAP.get(competition)
        if not mapped_comp:
            return ProviderResult(success=True, data=[], provider=self.provider_name, data_quality="empty")
            
        mapped_fixtures = []
        for item in events_json.get("data", []):
            event = item.get("event", {})
            league = item.get("event_type_en")
            
            if self.LEAGUE_MAP.get(league) != competition:
                continue
                
            kickoff_time = event.get("start_time")
            match_date = kickoff_time[:10] if kickoff_time else None
            if date and match_date != date:
                continue
                
            home_raw = event.get("home_team", "")
            away_raw = event.get("away_team", "")
            
            home_mapped = self._translate_team_name(home_raw)
            away_mapped = self._translate_team_name(away_raw)
            
            fixture_row = {
                "id": event.get("ev_id"),
                "competition": competition,
                "season": season or (match_date[:4] if match_date else None),
                "match_date": match_date,
                "kickoff_time": kickoff_time,
                "home_team": home_mapped,
                "away_team": away_mapped,
                "home_score": event.get("home_score"),
                "away_score": event.get("away_score"),
                "status": "finished" if event.get("state") == "finished" else "scheduled",
            }
            mapped_fixtures.append(map_fixture(self.provider_name, fixture_row))
            
        return ProviderResult(
            success=True,
            data=mapped_fixtures,
            provider=self.provider_name,
            data_quality="ok" if mapped_fixtures else "empty"
        )

    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        data = self._fetch_data()
        if not data:
            return ProviderResult(success=False, data=[], error="fetch_failed",
                                  provider=self.provider_name, data_quality="empty")
        events_json, odds_json = data
        
        events_map = {}
        fixtures_to_sync = []
        
        for item in events_json.get("data", []):
            event = item.get("event", {})
            ev_id = event.get("ev_id")
            if not ev_id:
                continue
            league = item.get("event_type_en")
            mapped_comp = self.LEAGUE_MAP.get(league)
            
            comp_name = mapped_comp if mapped_comp else league
            kickoff_time = event.get("start_time")
            match_date = kickoff_time[:10] if kickoff_time else None
            
            home_raw = event.get("home_team", "")
            away_raw = event.get("away_team", "")
            home_mapped = self._translate_team_name(home_raw)
            away_mapped = self._translate_team_name(away_raw)
            
            events_map[ev_id] = {
                "competition": comp_name,
                "match_date": match_date,
                "home_team": home_mapped,
                "away_team": away_mapped,
                "kickoff_time": kickoff_time,
                "home_score": event.get("home_score"),
                "away_score": event.get("away_score"),
                "status": "finished" if event.get("state") == "finished" else "scheduled",
            }
            
            fixture_row = {
                "id": ev_id,
                "competition": comp_name,
                "season": match_date[:4] if match_date else None,
                "match_date": match_date,
                "kickoff_time": kickoff_time,
                "home_team": home_mapped,
                "away_team": away_mapped,
                "home_score": event.get("home_score"),
                "away_score": event.get("away_score"),
                "status": "finished" if event.get("state") == "finished" else "scheduled",
            }
            fixtures_to_sync.append(map_fixture(self.provider_name, fixture_row))
            
        if fixtures_to_sync:
            try:
                enrichment_storage.upsert_fixtures(fixtures_to_sync)
                log.info("Automatically synced %s MacauSlot fixtures to fixtures_enriched.", len(fixtures_to_sync))
            except Exception as e:
                log.warning("Failed to auto-sync MacauSlot fixtures to database: %s", e)

        mapped_odds = []
        odds_data_list = odds_json.get("data", [])
        
        for item in odds_data_list:
            ev_id = item.get("ev_id")
            if not ev_id:
                continue
            
            if provider_match_id and ev_id != provider_match_id:
                continue
                
            event_meta = events_map.get(ev_id)
            if not event_meta:
                continue
                
            if competition and event_meta["competition"] != competition:
                continue
            if date and event_meta["match_date"] != date:
                continue
                
            mr_market = None
            for m in item.get("markets", []):
                if m.get("sort") == "MR":
                    mr_market = m
                    break
                    
            if not mr_market:
                continue
                
            home_odds = None
            draw_odds = None
            away_odds = None
            for oc in mr_market.get("outcomes", []):
                fb = oc.get("fb_result")
                rate = oc.get("rate")
                if fb == "H":
                    home_odds = float(rate) if rate else None
                elif fb == "D":
                    draw_odds = float(rate) if rate else None
                elif fb == "A":
                    away_odds = float(rate) if rate else None
                    
            if home_odds is None or draw_odds is None or away_odds is None:
                continue
                
            odds_row = {
                "match_id": ev_id,
                "competition": event_meta["competition"],
                "season": event_meta["match_date"][:4] if event_meta["match_date"] else None,
                "match_date": event_meta["match_date"],
                "home_team": event_meta["home_team"],
                "away_team": event_meta["away_team"],
                "bookmaker": "MacauSlot",
                "market_type": "1x2",
                "home_odds": home_odds,
                "draw_odds": draw_odds,
                "away_odds": away_odds,
                "timestamp": odds_json.get("systime") or self._now(),
            }
            mapped_odds.append(map_live_odds(self.provider_name, odds_row))
            
        return ProviderResult(
            success=True,
            data=mapped_odds,
            provider=self.provider_name,
            data_quality="ok" if mapped_odds else "empty"
        )
