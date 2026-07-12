import sys
import time
from pathlib import Path
from sqlalchemy import text

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.db.database import get_engine
e = get_engine()

with e.connect() as conn:
    print("Testing list_teams query performance...")
    
    # 1. Profile with competition = 'World Cup'
    t0 = time.perf_counter()
    sql = text("""
        SELECT t.name AS team,
               c.name AS competition,
               COUNT(m.id) AS match_count
        FROM teams t
        LEFT JOIN matches m ON (m.home_team_id = t.id OR m.away_team_id = t.id)
        LEFT JOIN competitions c ON m.competition_id = c.id
        WHERE c.name = :competition
        GROUP BY t.id, c.id
        ORDER BY match_count DESC
        LIMIT 80
    """)
    res = conn.execute(sql, {"competition": "World Cup"}).fetchall()
    t1 = time.perf_counter()
    print(f"World Cup query took {t1 - t0:.6f} seconds. Found {len(res)} teams.")

    # 2. Profile with competition = 'Premier League'
    t0 = time.perf_counter()
    res = conn.execute(sql, {"competition": "Premier League"}).fetchall()
    t1 = time.perf_counter()
    print(f"Premier League query took {t1 - t0:.6f} seconds. Found {len(res)} teams.")

    # 3. Profile without competition filter
    t0 = time.perf_counter()
    sql_all = text("""
        SELECT t.name AS team,
               c.name AS competition,
               COUNT(m.id) AS match_count
        FROM teams t
        LEFT JOIN matches m ON (m.home_team_id = t.id OR m.away_team_id = t.id)
        LEFT JOIN competitions c ON m.competition_id = c.id
        WHERE 1=1
        GROUP BY t.id, c.id
        ORDER BY match_count DESC
        LIMIT 200
    """)
    res = conn.execute(sql_all, {}).fetchall()
    t1 = time.perf_counter()
    print(f"No filter query took {t1 - t0:.6f} seconds. Found {len(res)} teams.")
