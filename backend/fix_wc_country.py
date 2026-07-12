import sys
sys.path.insert(0, '.')
from app.db.database import get_engine
from sqlalchemy import text

e = get_engine()
with e.connect() as conn:
    # Update World Cup country from 'Uruguay' to 'International'
    result = conn.execute(text("UPDATE competitions SET country = 'International' WHERE name = 'World Cup' AND country = 'Uruguay'"))
    conn.commit()
    print(f"Updated {result.rowcount} rows")
    
    # Verify
    r = conn.execute(text("SELECT id, name, country FROM competitions WHERE name = 'World Cup'")).fetchone()
    print(f"World Cup: country = '{r[2]}'")
