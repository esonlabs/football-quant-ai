import sys
sys.path.insert(0, '.')
from app.db.database import get_engine
from sqlalchemy import text

e = get_engine()
with e.connect() as conn:
    # Check competitions table
    rows = conn.execute(text("SELECT id, name, country FROM competitions ORDER BY name")).fetchall()
    print("=== Competitions ===")
    for r in rows:
        print(f"  id={r[0]}, name='{r[1]}', country='{r[2]}'")
    
    print()
    
    # Check World Cup matches - what seasons/years exist
    rows2 = conn.execute(text("""
        SELECT DISTINCT season, tournament_year, COUNT(*) as cnt
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        WHERE c.name = 'World Cup'
        GROUP BY season, tournament_year
        ORDER BY tournament_year
    """)).fetchall()
    print("=== World Cup seasons ===")
    for r in rows2:
        print(f"  season={r[0]}, year={r[1]}, matches={r[2]}")
    
    print()
    
    # Check 2026 matches - are any already finished?
    rows3 = conn.execute(text("""
        SELECT m.match_date, m.home_score, m.away_score, m.full_time_result,
               th.name as home, ta.name as away
        FROM matches m
        JOIN competitions c ON m.competition_id = c.id
        JOIN teams th ON m.home_team_id = th.id
        JOIN teams ta ON m.away_team_id = ta.id
        WHERE c.name = 'World Cup' AND m.tournament_year = 2026
        ORDER BY m.match_date
        LIMIT 20
    """)).fetchall()
    print("=== 2026 World Cup matches (first 20) ===")
    for r in rows3:
        print(f"  {r[0]}: {r[4]} vs {r[5]} | score={r[1]}-{r[2]} result={r[3]}")
