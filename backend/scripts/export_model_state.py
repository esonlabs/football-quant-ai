"""把训练好的模型状态导出为可被 production 加载的 JSON + SQLite 表。

设计目标:
- production predictor 路径(API 端点)需要"训练后的状态",而不是每次都重跑回测
- 状态包含:
  1. 每个模型 × 每个联赛的 temperature_scaling 温度参数 T
     (从最近一次 odds backtest 的 predictions 重新 fit,因 calibration_results 表
      没存 T 字段——这是个简化实现)
  2. 每队最新 ELO rating(从 elo_history 取 max(match_date) 的 elo_after)
  3. 球队 → 联赛映射,以及全局 ensemble 权重

输出:
- data/processed/model_state.json(主,人类可读,可 git)
- SQLite model_state 表(API 可直接 SELECT)

用法:
    python backend/scripts/export_model_state.py
"""
from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text
from tqdm import tqdm

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config  # type: ignore  # noqa: E402
else:
    from . import config  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("export_model_state")

# 这些常量原本在 app/models/ensemble.py 里,这里镜像过来
# 后续如 ensemble.DEFAULT_WEIGHTS 改了,这里需要同步
ENSEMBLE_WEIGHTS: dict[str, float] = {
    "elo": 0.30,
    "poisson": 0.35,
    "dixon_coles": 0.35,
}
# feature_adjusted_ensemble 的特征层最大概率移动
FEATURE_ADJUST_MAX_SHIFT: float = 0.06

# 支持的模型(与 schemas.backtest.SUPPORTED_MODELS 保持一致)
SUPPORTED_MODELS: tuple[str, ...] = (
    "elo",
    "poisson",
    "dixon_coles",
    "ensemble",
    "adaptive_ensemble",
    "feature_adjusted_ensemble",
)


def _ensure_model_state_table(engine) -> None:
    """SQLite: 建 model_state 表(若不存在)。"""
    with engine.begin() as conn:
        conn.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS model_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            state_key TEXT NOT NULL UNIQUE,
            state_value_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        log.info("model_state table ready")


def _fit_temperature_per_model_per_league(engine) -> dict[str, dict[str, Any]]:
    """从最近的 odds_provider backtest_predictions 重新 fit temperature_scaling T。

    Returns: { model_name: { competition: T, n_samples, log_loss_after } }
    """
    from app.backtesting.calibration import fit_temperature, apply_temperature
    from app.backtesting.backtest_metrics import log_loss as ll_fn

    out: dict[str, dict[str, Any]] = {}
    existing_temperatures: dict[str, dict[str, Any]] = {}
    existing_path = config.PROCESSED_DIR / "model_state.json"
    if existing_path.exists():
        try:
            existing_temperatures = json.loads(
                existing_path.read_text(encoding="utf-8")
            ).get("temperatures", {})
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("Could not read previous temperatures: %s", exc)
    with engine.connect() as conn:
        # 5 联赛 × 5 model 各自 fit
        for model_name in SUPPORTED_MODELS:
            out[model_name] = {}
            for competition in ("Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1"):
                # 取该 (model, competition) 下所有历史 backtest predictions
                # fit temperature 不依赖 odds
                rows = conn.execute(text("""
                    SELECT bp.home_win_probability, bp.draw_probability, bp.away_win_probability,
                           bp.actual_result
                    FROM backtest_predictions bp
                    JOIN backtest_runs br ON bp.run_id = br.run_id
                    WHERE bp.model_name = :m
                      AND bp.home_win_probability IS NOT NULL
                      AND br.competition = :c
                    ORDER BY bp.match_date
                    LIMIT 5000
                """), {"m": model_name, "c": competition}).fetchall()
                if len(rows) < 50:
                    previous = existing_temperatures.get(model_name, {}).get(competition)
                    if previous and int(previous.get("n_samples") or 0) >= 50:
                        out[model_name][competition] = {
                            **previous,
                            "note": "本次无新回测样本，继承上一版已验证校准参数",
                        }
                        log.warning(
                            "  %s / %s: only %d new samples; preserved previous T=%s (n=%s)",
                            model_name,
                            competition,
                            len(rows),
                            previous.get("temperature"),
                            previous.get("n_samples"),
                        )
                    else:
                        log.warning("  %s / %s: only %d samples, skip T fit", model_name, competition, len(rows))
                        out[model_name][competition] = {
                            "temperature": 1.0,
                            "n_samples": len(rows),
                            "log_loss_after": None,
                            "note": "样本不足,使用 T=1.0 (无校准)",
                        }
                    continue
                # 拟合并评估
                # 用 train/test 50/50 切(时间序前半 train,后半 test)
                cut = len(rows) // 2
                train = [dict(home_win_probability=r.home_win_probability,
                              draw_probability=r.draw_probability,
                              away_win_probability=r.away_win_probability,
                              actual_result=r.actual_result)
                         for r in rows[:cut]]
                test = [dict(home_win_probability=r.home_win_probability,
                             draw_probability=r.draw_probability,
                             away_win_probability=r.away_win_probability,
                             actual_result=r.actual_result)
                        for r in rows[cut:]]
                T = fit_temperature(train)
                # 在 test 上评估
                test_dicts = [
                    {
                        "home_win_probability": r["home_win_probability"],
                        "draw_probability": r["draw_probability"],
                        "away_win_probability": r["away_win_probability"],
                        "actual_result": r["actual_result"],
                    }
                    for r in test
                ]
                ll_before = ll_fn(test_dicts)
                cal_probs = [apply_temperature((r["home_win_probability"], r["draw_probability"],
                                                r["away_win_probability"]), T)
                             for r in test]
                # 把校准后概率塞回 test_dicts,再算 ll
                cal_dicts = [
                    {
                        "home_win_probability": p[0],
                        "draw_probability": p[1],
                        "away_win_probability": p[2],
                        "actual_result": r["actual_result"],
                    }
                    for p, r in zip(cal_probs, test)
                ]
                ll_after = ll_fn(cal_dicts)
                out[model_name][competition] = {
                    "temperature": round(T, 4),
                    "n_samples": len(rows),
                    "log_loss_before": round(ll_before, 4),
                    "log_loss_after": round(ll_after, 4),
                    "improvement": round(ll_before - ll_after, 4),
                }
                log.info(
                    "  %s / %s: T=%.4f, log_loss %.4f → %.4f (Δ=%.4f, n=%d)",
                    model_name, competition, T, ll_before, ll_after,
                    ll_before - ll_after, len(rows),
                )
    return out


def _load_latest_elos(engine) -> dict[str, dict[str, Any]]:
    """每队最新 ELO。Returns: { competition: { team: { elo, decay_elo, as_of } } }"""
    with engine.connect() as conn:
        rows = conn.execute(text("""
            WITH ranked AS (
                SELECT competition, team, match_date, elo_after, decay_elo_after,
                       ROW_NUMBER() OVER (PARTITION BY competition, team
                                          ORDER BY match_date DESC) AS rn
                FROM elo_history
            )
            SELECT competition, team, match_date, elo_after, decay_elo_after
            FROM ranked
            WHERE rn = 1
            ORDER BY competition, team
        """)).fetchall()
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        comp = r[0] or "Unknown"
        out.setdefault(comp, {})[r[1]] = {
            "elo": round(r[3], 2),
            "decay_elo": round(r[4], 2),
            "as_of": r[2],
        }
    log.info("latest ELOs: %d teams across %d competitions",
             sum(len(v) for v in out.values()), len(out))
    return out


def _load_ensemble_weights() -> dict[str, float]:
    """Ens weights are sourced from app.models.ensemble if available."""
    try:
        from app.models import ensemble
        return dict(getattr(ensemble, "DEFAULT_WEIGHTS", ENSEMBLE_WEIGHTS))
    except Exception:
        return dict(ENSEMBLE_WEIGHTS)


def main() -> int:
    t0 = time.time()
    log.info("=== export_model_state starting ===")
    engine = create_engine(f"sqlite:///{config.DB_PATH}", future=True)

    with tqdm(total=4, desc="export state", unit="step") as bar:
        bar.set_postfix(step="ensure table")
        _ensure_model_state_table(engine)
        bar.update(1)
        time.sleep(0.05)

        bar.set_postfix(step="fit temperatures")
        temperatures = _fit_temperature_per_model_per_league(engine)
        bar.update(1)
        time.sleep(0.05)

        bar.set_postfix(step="load ELOs")
        elos = _load_latest_elos(engine)
        bar.update(1)
        time.sleep(0.05)

        bar.set_postfix(step="write JSON + DB")
        # 拼装完整 state
        state = {
            "schema_version": "1.0",
            "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "source": {
                "db": str(config.DB_PATH),
                "method": "temperatures from backtest_predictions (previous validated values preserved when no new samples); ELOs rebuilt from elo_history",
            },
            "ensemble_weights": _load_ensemble_weights(),
            "feature_adjust_max_shift": FEATURE_ADJUST_MAX_SHIFT,
            "supported_models": list(SUPPORTED_MODELS),
            "temperatures": temperatures,
            "elos": elos,
        }

        # 写 JSON
        out_json: Path = config.PROCESSED_DIR / "model_state.json"
        io_utils_safe_mkdir(out_json.parent)
        out_json.write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        log.info("Wrote %s (%.1f KB)", out_json, out_json.stat().st_size / 1024)

        # 写 SQLite model_state 表(每 key 一行)
        with engine.begin() as conn:
            # 旧的 state 清掉
            conn.execute(text("DELETE FROM model_state"))
            now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
            rows = [
                ("ensemble_weights", json.dumps(state["ensemble_weights"]), now),
                ("feature_adjust_max_shift", json.dumps(state["feature_adjust_max_shift"]), now),
                ("supported_models", json.dumps(state["supported_models"]), now),
                ("temperatures", json.dumps(state["temperatures"]), now),
                ("elos", json.dumps(state["elos"]), now),
                ("generated_at", json.dumps(state["generated_at"]), now),
                ("schema_version", json.dumps(state["schema_version"]), now),
            ]
            for k, v, t in rows:
                conn.execute(text("""
                    INSERT INTO model_state (state_key, state_value_json, updated_at)
                    VALUES (:k, :v, :t)
                """), {"k": k, "v": v, "t": t})
        log.info("Wrote SQLite model_state (7 keys)")
        bar.update(1)

    log.info("=== export_model_state done in %.1fs ===", time.time() - t0)
    return 0


def io_utils_safe_mkdir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    sys.exit(main())
