"""第八阶段：用户子系统。

包含：users / auth_accounts / plans / subscriptions / usage_logs /
prediction_history / odds_analysis_history / backtest_history /
disclaimer_acknowledgements 的 SQL 访问封装 + 套餐种子写入。
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 表结构（保证幂等：CREATE TABLE IF NOT EXISTS）
# ---------------------------------------------------------------------------
SCHEMA_SQL: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        name TEXT,
        avatar_url TEXT,
        role TEXT NOT NULL DEFAULT 'free',
        plan_code TEXT NOT NULL DEFAULT 'free',
        status TEXT NOT NULL DEFAULT 'active',
        subscription_status TEXT NOT NULL DEFAULT 'none',
        subscription_current_period_end TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        last_login_at TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)",
    "CREATE INDEX IF NOT EXISTS idx_users_plan ON users(plan_code)",
    """
    CREATE TABLE IF NOT EXISTS auth_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        provider TEXT NOT NULL,
        provider_account_id TEXT NOT NULL,
        email TEXT,
        access_token_encrypted TEXT,
        refresh_token_encrypted TEXT,
        expires_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(provider, provider_account_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_auth_accounts_user ON auth_accounts(user_id)",
    """
    CREATE TABLE IF NOT EXISTS plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plan_code TEXT UNIQUE NOT NULL,
        plan_name TEXT NOT NULL,
        price_monthly REAL NOT NULL DEFAULT 0,
        price_yearly REAL NOT NULL DEFAULT 0,
        currency TEXT NOT NULL DEFAULT 'USD',
        daily_prediction_limit INTEGER NOT NULL DEFAULT 0,
        daily_odds_analysis_limit INTEGER NOT NULL DEFAULT 0,
        daily_backtest_limit INTEGER NOT NULL DEFAULT 0,
        can_export_pdf INTEGER NOT NULL DEFAULT 0,
        can_access_value_analysis INTEGER NOT NULL DEFAULT 0,
        can_access_backtest INTEGER NOT NULL DEFAULT 0,
        can_access_enrichment TEXT NOT NULL DEFAULT 'partial',
        can_access_admin INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS subscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subscription_id TEXT UNIQUE NOT NULL,
        user_id TEXT NOT NULL,
        plan_code TEXT NOT NULL,
        provider TEXT NOT NULL DEFAULT 'creem',
        provider_customer_id TEXT,
        provider_subscription_id TEXT,
        status TEXT NOT NULL DEFAULT 'none',
        current_period_start TEXT,
        current_period_end TEXT,
        cancel_at_period_end INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_subscriptions_user ON subscriptions(user_id)",
    """
    CREATE TABLE IF NOT EXISTS billing_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT UNIQUE NOT NULL,
        provider TEXT NOT NULL,
        event_type TEXT NOT NULL,
        user_id TEXT,
        subscription_id TEXT,
        raw_payload_json TEXT,
        processed INTEGER NOT NULL DEFAULT 0,
        error TEXT,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_billing_events_user ON billing_events(user_id)",
    """
    CREATE TABLE IF NOT EXISTS usage_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        usage_type TEXT NOT NULL,
        endpoint TEXT,
        resource_id TEXT,
        date TEXT NOT NULL,
        count INTEGER NOT NULL DEFAULT 1,
        metadata_json TEXT,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_usage_user_date ON usage_logs(user_id, date)",
    "CREATE INDEX IF NOT EXISTS idx_usage_type_date ON usage_logs(usage_type, date)",
    """
    CREATE TABLE IF NOT EXISTS prediction_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        history_id TEXT UNIQUE NOT NULL,
        user_id TEXT NOT NULL,
        competition TEXT,
        home_team TEXT,
        away_team TEXT,
        match_date TEXT,
        home_win_probability REAL,
        draw_probability REAL,
        away_win_probability REAL,
        confidence TEXT,
        feature_summary_json TEXT,
        enrichment_summary_json TEXT,
        explanation TEXT,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_pred_history_user ON prediction_history(user_id)",
    """
    CREATE TABLE IF NOT EXISTS odds_analysis_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        analysis_id TEXT UNIQUE NOT NULL,
        user_id TEXT NOT NULL,
        competition TEXT,
        home_team TEXT,
        away_team TEXT,
        match_date TEXT,
        odds_provider TEXT,
        home_odds REAL,
        draw_odds REAL,
        away_odds REAL,
        model_probabilities_json TEXT,
        ev_json TEXT,
        kelly_json TEXT,
        value_signal_json TEXT,
        explanation TEXT,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_odds_history_user ON odds_analysis_history(user_id)",
    """
    CREATE TABLE IF NOT EXISTS backtest_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        backtest_id TEXT UNIQUE NOT NULL,
        user_id TEXT NOT NULL,
        run_id TEXT,
        competition TEXT,
        season_start TEXT,
        season_end TEXT,
        models_json TEXT,
        metrics_json TEXT,
        report_path TEXT,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_backtest_history_user ON backtest_history(user_id)",
    """
    CREATE TABLE IF NOT EXISTS exported_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_id TEXT UNIQUE NOT NULL,
        user_id TEXT NOT NULL,
        report_type TEXT NOT NULL,
        source_id TEXT,
        title TEXT,
        format TEXT NOT NULL,
        file_path TEXT NOT NULL,
        public_share_token TEXT,
        is_public INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        expires_at TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_reports_user ON exported_reports(user_id)",
    """
    CREATE TABLE IF NOT EXISTS disclaimer_acknowledgements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        disclaimer_version TEXT NOT NULL,
        acknowledged_at TEXT NOT NULL,
        ip_address TEXT,
        user_agent TEXT,
        UNIQUE(user_id, disclaimer_version)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_disclaimer_user ON disclaimer_acknowledgements(user_id)",
    """
    CREATE TABLE IF NOT EXISTS admin_audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        admin_user_id TEXT NOT NULL,
        action TEXT NOT NULL,
        target_type TEXT,
        target_id TEXT,
        metadata_json TEXT,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_audit_admin ON admin_audit_logs(admin_user_id)",
]


def _add_column_if_missing(conn, table: str, column: str, ddl_type: str) -> None:
    """idempotent 列补齐：表已存在但缺某列时，ALTER TABLE ADD COLUMN。

    SQLite 的 CREATE TABLE IF NOT EXISTS 在表已存在时不会改 schema，
    老 DB（只有 4 列 plans）的列补齐靠这个 helper。
    """
    cols = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")


def ensure_tables(engine: Engine) -> None:
    """幂等创建第八阶段表。"""
    if engine is None:
        return
    with engine.begin() as conn:
        for sql in SCHEMA_SQL:
            conn.execute(text(sql))
        # 老 DB 兼容：如果 plans 表是早期版本（只 4 列），补齐所有业务列。
        # PRAGMA table_info 不会抛错——缺列就 ADD，已存在就跳过。
        for col, typ in [
            ("plan_name", "TEXT"),
            ("price_monthly", "REAL DEFAULT 0"),
            ("price_yearly", "REAL DEFAULT 0"),
            ("currency", "TEXT DEFAULT 'USD'"),
            ("daily_prediction_limit", "INTEGER DEFAULT 0"),
            ("daily_odds_analysis_limit", "INTEGER DEFAULT 0"),
            ("daily_backtest_limit", "INTEGER DEFAULT 0"),
            ("can_export_pdf", "INTEGER DEFAULT 0"),
            ("can_access_value_analysis", "INTEGER DEFAULT 0"),
            ("can_access_backtest", "INTEGER DEFAULT 0"),
            ("can_access_enrichment", "TEXT DEFAULT 'partial'"),
            ("can_access_admin", "INTEGER DEFAULT 0"),
            ("updated_at", "TEXT"),
        ]:
            _add_column_if_missing(conn, "plans", col, typ)


# ---------------------------------------------------------------------------
# 时间工具
# ---------------------------------------------------------------------------
def _now() -> str:
    # 兼容 Python 3.13:datetime.UTC 在 3.11+ 是模块级常量,但通过 `from datetime import datetime`
    # 拿不到。用 timezone.utc 等价实现。
    from datetime import timezone
    return datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
def create_user(
    db: Optional[Session],
    *,
    user_id: str,
    email: str,
    name: str,
    avatar_url: Optional[str],
    role: str = "free",
    plan_code: str = "free",
) -> None:
    if db is None:
        return
    db.execute(
        text("""
        INSERT INTO users
          (user_id, email, name, avatar_url, role, plan_code, status,
           subscription_status, created_at, updated_at)
        VALUES
          (:user_id, :email, :name, :avatar_url, :role, :plan_code, 'active',
           'none', :now, :now)
        """),
        {
            "user_id": user_id,
            "email": email,
            "name": name,
            "avatar_url": avatar_url,
            "role": role,
            "plan_code": plan_code,
            "now": _now(),
        },
    )
    db.commit()


def fetch_user_by_id(user_id: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(text("SELECT * FROM users WHERE user_id = :uid"), {"uid": user_id}).first()
        return _user_row_to_dict(row) if row else None
    finally:
        s.close()


def fetch_user_by_email(email: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(text("SELECT * FROM users WHERE LOWER(email) = LOWER(:e)"), {"e": email}).first()
        return _user_row_to_dict(row) if row else None
    finally:
        s.close()


def update_user_profile(
    user_id: str,
    *,
    name: Optional[str] = None,
    avatar_url: Optional[str] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            UPDATE users
               SET name = COALESCE(:name, name),
                   avatar_url = COALESCE(:avatar_url, avatar_url),
                   updated_at = :now
             WHERE user_id = :uid
            """),
            {"uid": user_id, "name": name, "avatar_url": avatar_url, "now": _now()},
        )
        s.commit()
    finally:
        s.close()


def update_user_plan(user_id: str, *, plan_code: str, role: str, subscription_status: str) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            UPDATE users
               SET plan_code = :plan_code,
                   role = :role,
                   subscription_status = :subscription_status,
                   updated_at = :now
             WHERE user_id = :uid
            """),
            {
                "uid": user_id,
                "plan_code": plan_code,
                "role": role,
                "subscription_status": subscription_status,
                "now": _now(),
            },
        )
        s.commit()
    finally:
        s.close()


def touch_last_login(user_id: str) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("UPDATE users SET last_login_at = :now WHERE user_id = :uid"),
            {"uid": user_id, "now": _now()},
        )
        s.commit()
    finally:
        s.close()


def list_users(
    *,
    role: Optional[str] = None,
    plan_code: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return []
    s = factory()
    try:
        sql = "SELECT * FROM users WHERE 1=1"
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if role:
            sql += " AND role = :role"
            params["role"] = role
        if plan_code:
            sql += " AND plan_code = :plan_code"
            params["plan_code"] = plan_code
        if search:
            sql += " AND (email LIKE :q OR name LIKE :q)"
            params["q"] = f"%{search}%"
        sql += " ORDER BY created_at DESC LIMIT :limit OFFSET :offset"
        rows = s.execute(text(sql), params).fetchall()
        return [_user_row_to_dict(r) for r in rows]
    finally:
        s.close()


def count_users() -> dict[str, int]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return {"total": 0, "free": 0, "pro": 0, "admin": 0}
    s = factory()
    try:
        rows = s.execute(text("SELECT role, COUNT(*) AS c FROM users GROUP BY role")).fetchall()
        out = {"total": 0, "free": 0, "pro": 0, "admin": 0}
        for r in rows:
            role = r.role or "free"
            c = int(r.c or 0)
            out["total"] += c
            if role in out:
                out[role] = c
            else:
                # 其它角色归到 free
                out["free"] += c
        return out
    finally:
        s.close()


def _user_row_to_dict(row: Any) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "user_id": row.user_id,
        "email": row.email,
        "name": row.name,
        "avatar_url": row.avatar_url,
        "role": row.role,
        "plan_code": row.plan_code,
        "status": row.status,
        "subscription_status": row.subscription_status,
        "subscription_current_period_end": getattr(row, "subscription_current_period_end", None),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "last_login_at": row.last_login_at,
        "needs_disclaimer_ack": False,  # 由 caller 决定
    }


# ---------------------------------------------------------------------------
# Auth accounts
# ---------------------------------------------------------------------------
def upsert_auth_account(
    *,
    user_id: str,
    provider: str,
    provider_account_id: str,
    email: str,
    access_token: Optional[str] = None,
    refresh_token: Optional[str] = None,
    expires_in: Optional[int] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        expires_at = None
        if expires_in is not None:
            try:
                from datetime import timedelta
                expires_at = (datetime.utcnow() + timedelta(seconds=int(expires_in))).isoformat(timespec="seconds")
            except (TypeError, ValueError):
                expires_at = None
        existing = s.execute(
            text("SELECT id FROM auth_accounts WHERE provider = :p AND provider_account_id = :pid"),
            {"p": provider, "pid": provider_account_id},
        ).first()
        if existing:
            s.execute(
                text("""
                UPDATE auth_accounts
                   SET user_id = :uid,
                       email = :e,
                       access_token_encrypted = :a,
                       refresh_token_encrypted = :r,
                       expires_at = :exp,
                       updated_at = :now
                 WHERE id = :id
                """),
                {
                    "uid": user_id,
                    "e": email,
                    "a": access_token,
                    "r": refresh_token,
                    "exp": expires_at,
                    "now": _now(),
                    "id": existing.id,
                },
            )
        else:
            s.execute(
                text("""
                INSERT INTO auth_accounts
                  (user_id, provider, provider_account_id, email,
                   access_token_encrypted, refresh_token_encrypted, expires_at,
                   created_at, updated_at)
                VALUES
                  (:uid, :p, :pid, :e, :a, :r, :exp, :now, :now)
                """),
                {
                    "uid": user_id,
                    "p": provider,
                    "pid": provider_account_id,
                    "e": email,
                    "a": access_token,
                    "r": refresh_token,
                    "exp": expires_at,
                    "now": _now(),
                },
            )
        s.commit()
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Plans
# ---------------------------------------------------------------------------
def upsert_plans(plans: list[dict[str, Any]]) -> int:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return 0
    s = factory()
    n = 0
    try:
        for p in plans:
            row = s.execute(text("SELECT id FROM plans WHERE plan_code = :c"), {"c": p["plan_code"]}).first()
            if row:
                s.execute(
                    text("""
                    UPDATE plans SET
                        plan_name = :name,
                        price_monthly = :pm,
                        price_yearly = :py,
                        currency = :cur,
                        daily_prediction_limit = :dp,
                        daily_odds_analysis_limit = :do,
                        daily_backtest_limit = :db,
                        can_export_pdf = :cp,
                        can_access_value_analysis = :cv,
                        can_access_backtest = :cb,
                        can_access_enrichment = :ce,
                        can_access_admin = :ca,
                        updated_at = :now
                    WHERE plan_code = :c
                    """),
                    {
                        "name": p["plan_name"],
                        "pm": p.get("price_monthly", 0),
                        "py": p.get("price_yearly", 0),
                        "cur": p.get("currency", "USD"),
                        "dp": p.get("daily_prediction_limit", 0),
                        "do": p.get("daily_odds_analysis_limit", 0),
                        "db": p.get("daily_backtest_limit", 0),
                        "cp": 1 if p.get("can_export_pdf") else 0,
                        "cv": 1 if p.get("can_access_value_analysis") else 0,
                        "cb": 1 if p.get("can_access_backtest") else 0,
                        "ce": str(p.get("can_access_enrichment", "partial")),
                        "ca": 1 if p.get("can_access_admin") else 0,
                        "now": _now(),
                        "c": p["plan_code"],
                    },
                )
            else:
                s.execute(
                    text("""
                    INSERT INTO plans
                      (plan_code, plan_name, price_monthly, price_yearly, currency,
                       daily_prediction_limit, daily_odds_analysis_limit, daily_backtest_limit,
                       can_export_pdf, can_access_value_analysis, can_access_backtest,
                       can_access_enrichment, can_access_admin, created_at, updated_at)
                    VALUES
                      (:c, :name, :pm, :py, :cur, :dp, :do, :db, :cp, :cv, :cb, :ce, :ca, :now, :now)
                    """),
                    {
                        "c": p["plan_code"],
                        "name": p["plan_name"],
                        "pm": p.get("price_monthly", 0),
                        "py": p.get("price_yearly", 0),
                        "cur": p.get("currency", "USD"),
                        "dp": p.get("daily_prediction_limit", 0),
                        "do": p.get("daily_odds_analysis_limit", 0),
                        "db": p.get("daily_backtest_limit", 0),
                        "cp": 1 if p.get("can_export_pdf") else 0,
                        "cv": 1 if p.get("can_access_value_analysis") else 0,
                        "cb": 1 if p.get("can_access_backtest") else 0,
                        "ce": str(p.get("can_access_enrichment", "partial")),
                        "ca": 1 if p.get("can_access_admin") else 0,
                        "now": _now(),
                    },
                )
            n += 1
        s.commit()
    finally:
        s.close()
    return n


def fetch_plan(plan_code: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(text("SELECT * FROM plans WHERE plan_code = :c"), {"c": plan_code}).first()
        return _plan_row_to_dict(row) if row else None
    finally:
        s.close()


def list_plans() -> list[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return []
    s = factory()
    try:
        rows = s.execute(text("SELECT * FROM plans ORDER BY price_monthly ASC")).fetchall()
        return [_plan_row_to_dict(r) for r in rows]
    finally:
        s.close()


def _plan_row_to_dict(row: Any) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "plan_code": row.plan_code,
        "plan_name": row.plan_name,
        "price_monthly": float(row.price_monthly or 0),
        "price_yearly": float(row.price_yearly or 0),
        "currency": row.currency or "USD",
        "daily_prediction_limit": int(row.daily_prediction_limit or 0),
        "daily_odds_analysis_limit": int(row.daily_odds_analysis_limit or 0),
        "daily_backtest_limit": int(row.daily_backtest_limit or 0),
        "can_export_pdf": bool(row.can_export_pdf),
        "can_access_value_analysis": bool(row.can_access_value_analysis),
        "can_access_backtest": bool(row.can_access_backtest),
        "can_access_enrichment": row.can_access_enrichment or "partial",
        "can_access_admin": bool(row.can_access_admin),
    }


# ---------------------------------------------------------------------------
# Subscriptions
# ---------------------------------------------------------------------------
def upsert_subscription(
    *,
    subscription_id: str,
    user_id: str,
    plan_code: str,
    provider: str,
    provider_customer_id: Optional[str],
    provider_subscription_id: Optional[str],
    status: str,
    current_period_start: Optional[str] = None,
    current_period_end: Optional[str] = None,
    cancel_at_period_end: bool = False,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        existing = s.execute(text("SELECT id FROM subscriptions WHERE subscription_id = :s"), {"s": subscription_id}).first()
        if existing:
            s.execute(
                text("""
                UPDATE subscriptions SET
                  user_id = :uid, plan_code = :pc, provider = :prov,
                  provider_customer_id = :pcu, provider_subscription_id = :psid,
                  status = :st, current_period_start = :cps, current_period_end = :cpe,
                  cancel_at_period_end = :cap, updated_at = :now
                WHERE subscription_id = :s
                """),
                {
                    "uid": user_id,
                    "pc": plan_code,
                    "prov": provider,
                    "pcu": provider_customer_id,
                    "psid": provider_subscription_id,
                    "st": status,
                    "cps": current_period_start,
                    "cpe": current_period_end,
                    "cap": 1 if cancel_at_period_end else 0,
                    "now": _now(),
                    "s": subscription_id,
                },
            )
        else:
            s.execute(
                text("""
                INSERT INTO subscriptions
                  (subscription_id, user_id, plan_code, provider,
                   provider_customer_id, provider_subscription_id, status,
                   current_period_start, current_period_end, cancel_at_period_end,
                   created_at, updated_at)
                VALUES
                  (:s, :uid, :pc, :prov, :pcu, :psid, :st, :cps, :cpe, :cap, :now, :now)
                """),
                {
                    "s": subscription_id,
                    "uid": user_id,
                    "pc": plan_code,
                    "prov": provider,
                    "pcu": provider_customer_id,
                    "psid": provider_subscription_id,
                    "st": status,
                    "cps": current_period_start,
                    "cpe": current_period_end,
                    "cap": 1 if cancel_at_period_end else 0,
                    "now": _now(),
                },
            )
        s.commit()
    finally:
        s.close()


def fetch_subscription_for_user(user_id: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(
            text("""
            SELECT * FROM subscriptions
             WHERE user_id = :uid
             ORDER BY created_at DESC LIMIT 1
            """),
            {"uid": user_id},
        ).first()
        return _sub_row_to_dict(row) if row else None
    finally:
        s.close()


def list_subscriptions(*, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return []
    s = factory()
    try:
        rows = s.execute(
            text("SELECT * FROM subscriptions ORDER BY created_at DESC LIMIT :lim OFFSET :off"),
            {"lim": limit, "off": offset},
        ).fetchall()
        return [_sub_row_to_dict(r) for r in rows]
    finally:
        s.close()


def count_active_subscriptions() -> int:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return 0
    s = factory()
    try:
        row = s.execute(text("SELECT COUNT(*) AS c FROM subscriptions WHERE status = 'active'")).first()
        return int(row.c or 0) if row else 0
    finally:
        s.close()


def _sub_row_to_dict(row: Any) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "subscription_id": row.subscription_id,
        "user_id": row.user_id,
        "plan_code": row.plan_code,
        "provider": row.provider,
        "provider_customer_id": row.provider_customer_id,
        "provider_subscription_id": row.provider_subscription_id,
        "status": row.status,
        "current_period_start": row.current_period_start,
        "current_period_end": row.current_period_end,
        "cancel_at_period_end": bool(row.cancel_at_period_end),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


# ---------------------------------------------------------------------------
# Billing events
# ---------------------------------------------------------------------------
def insert_billing_event(
    *,
    event_id: str,
    provider: str,
    event_type: str,
    user_id: Optional[str],
    subscription_id: Optional[str],
    raw_payload: Optional[dict[str, Any]],
    processed: bool = False,
    error: Optional[str] = None,
) -> bool:
    """幂等：event_id 唯一，重复返回 False。"""
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return False
    s = factory()
    try:
        existing = s.execute(text("SELECT id FROM billing_events WHERE event_id = :e"), {"e": event_id}).first()
        if existing:
            return False
        s.execute(
            text("""
            INSERT INTO billing_events
              (event_id, provider, event_type, user_id, subscription_id, raw_payload_json,
               processed, error, created_at)
            VALUES
              (:e, :prov, :et, :uid, :sid, :raw, :p, :err, :now)
            """),
            {
                "e": event_id,
                "prov": provider,
                "et": event_type,
                "uid": user_id,
                "sid": subscription_id,
                "raw": json.dumps(raw_payload or {}, ensure_ascii=False),
                "p": 1 if processed else 0,
                "err": error,
                "now": _now(),
            },
        )
        s.commit()
        return True
    except Exception as exc:  # noqa: BLE001
        log.exception("insert_billing_event failed: %s", exc)
        s.rollback()
        return False
    finally:
        s.close()


def mark_billing_event(event_id: str, *, processed: bool, error: Optional[str] = None) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("UPDATE billing_events SET processed = :p, error = :err WHERE event_id = :e"),
            {"e": event_id, "p": 1 if processed else 0, "err": error},
        )
        s.commit()
    finally:
        s.close()


def list_billing_events(*, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return []
    s = factory()
    try:
        rows = s.execute(
            text("SELECT * FROM billing_events ORDER BY created_at DESC LIMIT :lim OFFSET :off"),
            {"lim": limit, "off": offset},
        ).fetchall()
        return [
            {
                "event_id": r.event_id,
                "provider": r.provider,
                "event_type": r.event_type,
                "user_id": r.user_id,
                "subscription_id": r.subscription_id,
                "processed": bool(r.processed),
                "error": r.error,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Usage logs
# ---------------------------------------------------------------------------
def record_usage(
    *,
    user_id: str,
    usage_type: str,
    endpoint: Optional[str],
    resource_id: Optional[str],
    date_iso: str,
    count: int = 1,
    metadata: Optional[dict[str, Any]] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            INSERT INTO usage_logs
              (user_id, usage_type, endpoint, resource_id, date, count, metadata_json, created_at)
            VALUES
              (:uid, :ut, :ep, :rid, :date, :c, :meta, :now)
            """),
            {
                "uid": user_id,
                "ut": usage_type,
                "ep": endpoint,
                "rid": resource_id,
                "date": date_iso,
                "c": count,
                "meta": json.dumps(metadata or {}, ensure_ascii=False),
                "now": _now(),
            },
        )
        s.commit()
    finally:
        s.close()


def count_usage_today(*, user_id: str, usage_type: str, date_iso: str) -> int:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return 0
    s = factory()
    try:
        row = s.execute(
            text("""
            SELECT COALESCE(SUM(count), 0) AS c
              FROM usage_logs
             WHERE user_id = :uid
               AND usage_type = :ut
               AND date = :d
            """),
            {"uid": user_id, "ut": usage_type, "d": date_iso},
        ).first()
        return int(row.c or 0) if row else 0
    finally:
        s.close()


def count_usage_today_by_type(date_iso: str) -> dict[str, int]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return {}
    s = factory()
    try:
        rows = s.execute(
            text("""
            SELECT usage_type, COALESCE(SUM(count), 0) AS c
              FROM usage_logs
             WHERE date = :d
             GROUP BY usage_type
            """),
            {"d": date_iso},
        ).fetchall()
        return {r.usage_type: int(r.c or 0) for r in rows}
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Prediction history
# ---------------------------------------------------------------------------
def insert_prediction_history(*, history_id: str, user_id: str, payload: dict[str, Any]) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        # 兼容老表:加 state_version 列(若不存在)
        cols = [r[1] for r in s.execute(text("PRAGMA table_info(prediction_history)")).fetchall()]
        if "state_version" not in cols:
            s.execute(text("ALTER TABLE prediction_history ADD COLUMN state_version TEXT NOT NULL DEFAULT ''"))
            s.commit()
        s.execute(
            text("""
            INSERT INTO prediction_history
              (history_id, user_id, competition, home_team, away_team, match_date,
               home_win_probability, draw_probability, away_win_probability, confidence,
               feature_summary_json, enrichment_summary_json, explanation, state_version,
               created_at)
            VALUES
              (:hid, :uid, :comp, :home, :away, :md, :hwp, :dp, :awp, :conf, :fs, :es, :exp, :sv, :now)
            """),
            {
                "hid": history_id,
                "uid": user_id,
                "comp": payload.get("competition"),
                "home": payload.get("home_team"),
                "away": payload.get("away_team"),
                "md": payload.get("match_date"),
                "hwp": payload.get("home_win_probability"),
                "dp": payload.get("draw_probability"),
                "awp": payload.get("away_win_probability"),
                "conf": payload.get("confidence"),
                "fs": json.dumps(payload.get("feature_summary") or {}, ensure_ascii=False),
                "es": json.dumps(payload.get("enrichment_summary") or {}, ensure_ascii=False),
                "exp": payload.get("explanation"),
                "sv": payload.get("state_version", ""),
                "now": _now(),
            },
        )
        s.commit()
    finally:
        s.close()


def list_prediction_history(
    *, user_id: str, limit: int = 50, offset: int = 0
) -> tuple[list[dict[str, Any]], int]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return [], 0
    s = factory()
    try:
        total_row = s.execute(
            text("SELECT COUNT(*) AS c FROM prediction_history WHERE user_id = :uid"),
            {"uid": user_id},
        ).first()
        total = int(total_row.c or 0) if total_row else 0
        rows = s.execute(
            text("""
            SELECT * FROM prediction_history
             WHERE user_id = :uid
             ORDER BY created_at DESC
             LIMIT :lim OFFSET :off
            """),
            {"uid": user_id, "lim": limit, "off": offset},
        ).fetchall()
        items = [
            {
                "history_id": r.history_id,
                "competition": r.competition,
                "home_team": r.home_team,
                "away_team": r.away_team,
                "match_date": r.match_date,
                "home_win_probability": r.home_win_probability,
                "draw_probability": r.draw_probability,
                "away_win_probability": r.away_win_probability,
                "confidence": r.confidence,
                "explanation": r.explanation,
                "created_at": r.created_at,
            }
            for r in rows
        ]
        return items, total
    finally:
        s.close()


def fetch_prediction_history(history_id: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(
            text("SELECT * FROM prediction_history WHERE history_id = :h"),
            {"h": history_id},
        ).first()
        if not row:
            return None
        return {
            "history_id": row.history_id,
            "user_id": row.user_id,
            "competition": row.competition,
            "home_team": row.home_team,
            "away_team": row.away_team,
            "match_date": row.match_date,
            "home_win_probability": row.home_win_probability,
            "draw_probability": row.draw_probability,
            "away_win_probability": row.away_win_probability,
            "confidence": row.confidence,
            "feature_summary": _safe_json(row.feature_summary_json),
            "enrichment_summary": _safe_json(row.enrichment_summary_json),
            "explanation": row.explanation,
            "created_at": row.created_at,
        }
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Odds analysis history
# ---------------------------------------------------------------------------
def insert_odds_analysis_history(*, analysis_id: str, user_id: str, payload: dict[str, Any]) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            INSERT INTO odds_analysis_history
              (analysis_id, user_id, competition, home_team, away_team, match_date,
               odds_provider, home_odds, draw_odds, away_odds,
               model_probabilities_json, ev_json, kelly_json, value_signal_json,
               explanation, created_at)
            VALUES
              (:aid, :uid, :comp, :home, :away, :md, :prov, :ho, :do, :ao,
               :mp, :ev, :kl, :vs, :exp, :now)
            """),
            {
                "aid": analysis_id,
                "uid": user_id,
                "comp": payload.get("competition"),
                "home": payload.get("home_team"),
                "away": payload.get("away_team"),
                "md": payload.get("match_date"),
                "prov": payload.get("odds_provider"),
                "ho": payload.get("home_odds"),
                "do": payload.get("draw_odds"),
                "ao": payload.get("away_odds"),
                "mp": json.dumps(payload.get("model_probabilities") or {}, ensure_ascii=False),
                "ev": json.dumps(payload.get("ev") or {}, ensure_ascii=False),
                "kl": json.dumps(payload.get("kelly") or {}, ensure_ascii=False),
                "vs": json.dumps(payload.get("value_signal") or {}, ensure_ascii=False),
                "exp": payload.get("explanation"),
                "now": _now(),
            },
        )
        s.commit()
    finally:
        s.close()


def list_odds_analysis_history(
    *, user_id: str, limit: int = 50, offset: int = 0
) -> tuple[list[dict[str, Any]], int]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return [], 0
    s = factory()
    try:
        total_row = s.execute(
            text("SELECT COUNT(*) AS c FROM odds_analysis_history WHERE user_id = :uid"),
            {"uid": user_id},
        ).first()
        total = int(total_row.c or 0) if total_row else 0
        rows = s.execute(
            text("""
            SELECT * FROM odds_analysis_history
             WHERE user_id = :uid
             ORDER BY created_at DESC
             LIMIT :lim OFFSET :off
            """),
            {"uid": user_id, "lim": limit, "off": offset},
        ).fetchall()
        items = [
            {
                "analysis_id": r.analysis_id,
                "competition": r.competition,
                "home_team": r.home_team,
                "away_team": r.away_team,
                "match_date": r.match_date,
                "odds_provider": r.odds_provider,
                "home_odds": r.home_odds,
                "draw_odds": r.draw_odds,
                "away_odds": r.away_odds,
                "explanation": r.explanation,
                "created_at": r.created_at,
            }
            for r in rows
        ]
        return items, total
    finally:
        s.close()


def fetch_odds_analysis(analysis_id: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(
            text("SELECT * FROM odds_analysis_history WHERE analysis_id = :a"),
            {"a": analysis_id},
        ).first()
        if not row:
            return None
        return {
            "analysis_id": row.analysis_id,
            "user_id": row.user_id,
            "competition": row.competition,
            "home_team": row.home_team,
            "away_team": row.away_team,
            "match_date": row.match_date,
            "odds_provider": row.odds_provider,
            "home_odds": row.home_odds,
            "draw_odds": row.draw_odds,
            "away_odds": row.away_odds,
            "model_probabilities": _safe_json(row.model_probabilities_json),
            "ev": _safe_json(row.ev_json),
            "kelly": _safe_json(row.kelly_json),
            "value_signal": _safe_json(row.value_signal_json),
            "explanation": row.explanation,
            "created_at": row.created_at,
        }
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Backtest history
# ---------------------------------------------------------------------------
def insert_backtest_history(
    *,
    backtest_id: str,
    user_id: str,
    run_id: str,
    competition: str,
    season_start: str,
    season_end: str,
    models: list[str],
    metrics_summary: dict[str, Any],
    report_path: Optional[str] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            INSERT INTO backtest_history
              (backtest_id, user_id, run_id, competition, season_start, season_end,
               models_json, metrics_json, report_path, created_at)
            VALUES
              (:bid, :uid, :rid, :comp, :ss, :se, :mods, :metrics, :rp, :now)
            """),
            {
                "bid": backtest_id,
                "uid": user_id,
                "rid": run_id,
                "comp": competition,
                "ss": season_start,
                "se": season_end,
                "mods": json.dumps(models or [], ensure_ascii=False),
                "metrics": json.dumps(metrics_summary or {}, ensure_ascii=False),
                "rp": report_path,
                "now": _now(),
            },
        )
        s.commit()
    finally:
        s.close()


def list_backtest_history(
    *, user_id: str, limit: int = 50, offset: int = 0
) -> tuple[list[dict[str, Any]], int]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return [], 0
    s = factory()
    try:
        total_row = s.execute(
            text("SELECT COUNT(*) AS c FROM backtest_history WHERE user_id = :uid"),
            {"uid": user_id},
        ).first()
        total = int(total_row.c or 0) if total_row else 0
        rows = s.execute(
            text("""
            SELECT * FROM backtest_history
             WHERE user_id = :uid
             ORDER BY created_at DESC
             LIMIT :lim OFFSET :off
            """),
            {"uid": user_id, "lim": limit, "off": offset},
        ).fetchall()
        items = [
            {
                "backtest_id": r.backtest_id,
                "run_id": r.run_id,
                "competition": r.competition,
                "season_start": r.season_start,
                "season_end": r.season_end,
                "models": _safe_json(r.models_json) or [],
                "metrics": _safe_json(r.metrics_json) or {},
                "report_path": r.report_path,
                "created_at": r.created_at,
            }
            for r in rows
        ]
        return items, total
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Exported reports
# ---------------------------------------------------------------------------
def insert_exported_report(
    *,
    report_id: str,
    user_id: str,
    report_type: str,
    source_id: Optional[str],
    title: str,
    format: str,
    file_path: str,
    is_public: bool = False,
    public_share_token: Optional[str] = None,
    expires_at: Optional[str] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            INSERT INTO exported_reports
              (report_id, user_id, report_type, source_id, title, format, file_path,
               public_share_token, is_public, created_at, expires_at)
            VALUES
              (:rid, :uid, :rt, :sid, :title, :fmt, :fp, :tok, :pub, :now, :exp)
            """),
            {
                "rid": report_id,
                "uid": user_id,
                "rt": report_type,
                "sid": source_id,
                "title": title,
                "fmt": format,
                "fp": file_path,
                "tok": public_share_token,
                "pub": 1 if is_public else 0,
                "now": _now(),
                "exp": expires_at,
            },
        )
        s.commit()
    finally:
        s.close()


def fetch_exported_report(report_id: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(
            text("SELECT * FROM exported_reports WHERE report_id = :r"),
            {"r": report_id},
        ).first()
        return _report_row_to_dict(row) if row else None
    finally:
        s.close()


def fetch_exported_report_by_token(token: str) -> Optional[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(
            text("SELECT * FROM exported_reports WHERE public_share_token = :t"),
            {"t": token},
        ).first()
        return _report_row_to_dict(row) if row else None
    finally:
        s.close()


def list_exported_reports(
    *, user_id: Optional[str] = None, limit: int = 50, offset: int = 0
) -> tuple[list[dict[str, Any]], int]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return [], 0
    s = factory()
    try:
        if user_id:
            total_row = s.execute(
                text("SELECT COUNT(*) AS c FROM exported_reports WHERE user_id = :uid"),
                {"uid": user_id},
            ).first()
            total = int(total_row.c or 0) if total_row else 0
            rows = s.execute(
                text("""
                SELECT * FROM exported_reports
                 WHERE user_id = :uid
                 ORDER BY created_at DESC
                 LIMIT :lim OFFSET :off
                """),
                {"uid": user_id, "lim": limit, "off": offset},
            ).fetchall()
        else:
            total_row = s.execute(text("SELECT COUNT(*) AS c FROM exported_reports")).first()
            total = int(total_row.c or 0) if total_row else 0
            rows = s.execute(
                text("""
                SELECT * FROM exported_reports
                 ORDER BY created_at DESC
                 LIMIT :lim OFFSET :off
                """),
                {"lim": limit, "off": offset},
            ).fetchall()
        return [_report_row_to_dict(r) for r in rows], total
    finally:
        s.close()


def delete_exported_report(report_id: str, *, user_id: Optional[str] = None) -> bool:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return False
    s = factory()
    try:
        if user_id:
            r = s.execute(
                text("DELETE FROM exported_reports WHERE report_id = :r AND user_id = :uid"),
                {"r": report_id, "uid": user_id},
            )
        else:
            r = s.execute(
                text("DELETE FROM exported_reports WHERE report_id = :r"),
                {"r": report_id},
            )
        s.commit()
        return (r.rowcount or 0) > 0
    finally:
        s.close()


def update_report_share(report_id: str, *, is_public: bool, token: Optional[str]) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("UPDATE exported_reports SET is_public = :p, public_share_token = :t WHERE report_id = :r"),
            {"p": 1 if is_public else 0, "t": token, "r": report_id},
        )
        s.commit()
    finally:
        s.close()


def _report_row_to_dict(row: Any) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "report_id": row.report_id,
        "user_id": row.user_id,
        "report_type": row.report_type,
        "source_id": row.source_id,
        "title": row.title,
        "format": row.format,
        "file_path": row.file_path,
        "public_share_token": row.public_share_token,
        "is_public": bool(row.is_public),
        "created_at": row.created_at,
        "expires_at": row.expires_at,
    }


# ---------------------------------------------------------------------------
# Disclaimer acknowledgements
# ---------------------------------------------------------------------------
def upsert_disclaimer_ack(
    *,
    user_id: str,
    version: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        existing = s.execute(
            text("""
            SELECT id FROM disclaimer_acknowledgements
             WHERE user_id = :uid AND disclaimer_version = :v
            """),
            {"uid": user_id, "v": version},
        ).first()
        if existing:
            s.execute(
                text("""
                UPDATE disclaimer_acknowledgements
                   SET acknowledged_at = :now,
                       ip_address = :ip,
                       user_agent = :ua
                 WHERE id = :id
                """),
                {
                    "now": _now(),
                    "ip": ip_address,
                    "ua": user_agent,
                    "id": existing.id,
                },
            )
        else:
            s.execute(
                text("""
                INSERT INTO disclaimer_acknowledgements
                  (user_id, disclaimer_version, acknowledged_at, ip_address, user_agent)
                VALUES
                  (:uid, :v, :now, :ip, :ua)
                """),
                {
                    "uid": user_id,
                    "v": version,
                    "now": _now(),
                    "ip": ip_address,
                    "ua": user_agent,
                },
            )
        s.commit()
    finally:
        s.close()


def fetch_disclaimer_ack(user_id: str, version: str) -> Optional[dict[str, Any]]:
    if user_id == "anonymous_admin":
        return {
            "user_id": "anonymous_admin",
            "disclaimer_version": version,
            "acknowledged_at": "2026-06-13T00:00:00Z",
            "ip_address": "127.0.0.1",
            "user_agent": "system",
        }
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return None
    s = factory()
    try:
        row = s.execute(
            text("""
            SELECT * FROM disclaimer_acknowledgements
             WHERE user_id = :uid AND disclaimer_version = :v
             ORDER BY acknowledged_at DESC LIMIT 1
            """),
            {"uid": user_id, "v": version},
        ).first()
        if not row:
            return None
        return {
            "user_id": row.user_id,
            "disclaimer_version": row.disclaimer_version,
            "acknowledged_at": row.acknowledged_at,
            "ip_address": row.ip_address,
            "user_agent": row.user_agent,
        }
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Admin audit logs
# ---------------------------------------------------------------------------
def insert_audit_log(
    *,
    admin_user_id: str,
    action: str,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> None:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return
    s = factory()
    try:
        s.execute(
            text("""
            INSERT INTO admin_audit_logs
              (admin_user_id, action, target_type, target_id, metadata_json, created_at)
            VALUES
              (:uid, :act, :tt, :tid, :meta, :now)
            """),
            {
                "uid": admin_user_id,
                "act": action,
                "tt": target_type,
                "tid": target_id,
                "meta": json.dumps(metadata or {}, ensure_ascii=False),
                "now": _now(),
            },
        )
        s.commit()
    finally:
        s.close()


def list_audit_logs(*, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    from ..db.database import get_session_local

    factory = get_session_local()
    if factory is None:
        return []
    s = factory()
    try:
        rows = s.execute(
            text("SELECT * FROM admin_audit_logs ORDER BY created_at DESC LIMIT :lim OFFSET :off"),
            {"lim": limit, "off": offset},
        ).fetchall()
        return [
            {
                "admin_user_id": r.admin_user_id,
                "action": r.action,
                "target_type": r.target_type,
                "target_id": r.target_id,
                "metadata": _safe_json(r.metadata_json),
                "created_at": r.created_at,
            }
            for r in rows
        ]
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _safe_json(s: Any) -> Any:
    if not s:
        return None
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Namespace 兼容层：允许 `from app.user import user_storage`。
# ---------------------------------------------------------------------------
class _UserStorageNS:
    """把模块内所有函数 / 表 / 字段打包成命名空间对象。"""

    SCHEMA_SQL = SCHEMA_SQL
    ensure_tables = staticmethod(ensure_tables)
    create_user = staticmethod(create_user)
    fetch_user_by_id = staticmethod(fetch_user_by_id)
    fetch_user_by_email = staticmethod(fetch_user_by_email)
    update_user_profile = staticmethod(update_user_profile)
    update_user_plan = staticmethod(update_user_plan)
    touch_last_login = staticmethod(touch_last_login)
    list_users = staticmethod(list_users)
    count_users = staticmethod(count_users)
    upsert_auth_account = staticmethod(upsert_auth_account)
    upsert_plans = staticmethod(upsert_plans)
    fetch_plan = staticmethod(fetch_plan)
    list_plans = staticmethod(list_plans)
    upsert_subscription = staticmethod(upsert_subscription)
    fetch_subscription_for_user = staticmethod(fetch_subscription_for_user)
    list_subscriptions = staticmethod(list_subscriptions)
    count_active_subscriptions = staticmethod(count_active_subscriptions)
    insert_billing_event = staticmethod(insert_billing_event)
    mark_billing_event = staticmethod(mark_billing_event)
    list_billing_events = staticmethod(list_billing_events)
    record_usage = staticmethod(record_usage)
    count_usage_today = staticmethod(count_usage_today)
    count_usage_today_by_type = staticmethod(count_usage_today_by_type)
    insert_prediction_history = staticmethod(insert_prediction_history)
    list_prediction_history = staticmethod(list_prediction_history)
    fetch_prediction_history = staticmethod(fetch_prediction_history)
    insert_odds_analysis_history = staticmethod(insert_odds_analysis_history)
    list_odds_analysis_history = staticmethod(list_odds_analysis_history)
    fetch_odds_analysis = staticmethod(fetch_odds_analysis)
    insert_backtest_history = staticmethod(insert_backtest_history)
    list_backtest_history = staticmethod(list_backtest_history)
    insert_exported_report = staticmethod(insert_exported_report)
    fetch_exported_report = staticmethod(fetch_exported_report)
    fetch_exported_report_by_token = staticmethod(fetch_exported_report_by_token)
    list_exported_reports = staticmethod(list_exported_reports)
    delete_exported_report = staticmethod(delete_exported_report)
    update_report_share = staticmethod(update_report_share)
    upsert_disclaimer_ack = staticmethod(upsert_disclaimer_ack)
    fetch_disclaimer_ack = staticmethod(fetch_disclaimer_ack)
    insert_audit_log = staticmethod(insert_audit_log)
    list_audit_logs = staticmethod(list_audit_logs)
    _now = staticmethod(_now)


user_storage = _UserStorageNS()
