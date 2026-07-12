# Football Quant AI

[简体中文](README.md) | [English](README_EN.md)

A local-first and reproducible football data engineering and probability analysis platform. It combines data collection and cleaning, a SQLite data layer, an adaptive Elo / Poisson / Dixon-Coles ensemble, a FastAPI backend, and a Next.js visualization frontend.

> This project is intended for data analysis, research, and education only. It does not provide betting or financial advice, and its models cannot guarantee future match results.

## Features

- Normalizes public World Cup and major European league match data
- Produces win/draw/loss probabilities with Elo, Poisson, Dixon-Coles, and an adaptive ensemble
- Provides score distributions, model breakdowns, coverage reports, backtesting, and odds-value analysis
- Supports optional providers for injuries, lineups, xG, and live odds; unavailable fields remain empty and are never fabricated
- Includes a documented FastAPI service and a responsive Next.js 14 web interface
- Offers optional accounts, quotas, reports, administration, OAuth, and billing integrations

## Technology

- Backend: Python 3.10+, FastAPI, SQLAlchemy, pandas, and scikit-learn
- Models: Elo, Poisson, Dixon-Coles, probability calibration, and adaptive ensembles
- Frontend: Next.js 14, React 18, TypeScript, Tailwind CSS, and Recharts
- Storage: SQLite by default for development; PostgreSQL can be added for production

## Repository Structure

```text
football-quant-ai/
├── backend/
│   ├── app/              # APIs, models, services, providers, and data access
│   ├── scripts/          # Data pipelines, imports, backtests, and reports
│   ├── tests/            # Backend tests
│   └── main.py           # FastAPI entry point
├── frontend/
│   ├── app/              # Next.js App Router pages
│   ├── components/       # UI components
│   └── lib/              # API client, types, SEO, and calculators
├── data/
│   ├── raw/              # Raw data; some content is intentionally excluded from Git
│   ├── processed/        # Reproducible processed artifacts
│   └── templates/        # Manual import templates
├── .env.example          # Configuration template without secrets
└── DATA_SOURCES.md       # Data provenance and licensing boundaries
```

## Quick Start

### 1. Backend

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m pip install -r backend/requirements-dev.txt
copy .env.example .env  # Windows; use cp on macOS/Linux
cd backend
python -m uvicorn main:app --reload
```

The backend runs at `http://127.0.0.1:8000` by default. Interactive API documentation is available at `/docs`.

### 2. Frontend

```bash
cd frontend
npm ci
npm run dev
```

The frontend runs at `http://localhost:3000` by default. Set `NEXT_PUBLIC_API_BASE_URL` if the backend uses a different address.

### 3. Data Pipeline (Optional)

Run from the repository root:

```bash
python backend/scripts/run_all_pipeline.py
```

To rebuild the database from existing processed data without downloading again:

```bash
python backend/scripts/run_all_pipeline.py --skip-fetch
```

The pipeline never invents fields missing from upstream sources. Network and parsing failures are recorded in coverage reports instead of being silently replaced with synthetic values.

### Refresh the Real Prediction State

Update the 2026 World Cup with the latest publicly confirmed results (unfinished matches are never inferred):

```bash
python backend/scripts/update_worldcup_2026_results.py
```

The updater validates the complete 104-match schedule, atomically refreshes SQLite and both match CSVs, and creates a database backup before writing. Penalty shoot-outs currently retain the score after 120 minutes; unconfirmed fixtures remain scheduled without a result.

After updating match data, rebuild features and export a new model state:

```bash
python backend/scripts/build_features.py
python backend/scripts/export_model_state.py
```

Synchronize a configured real odds provider:

```bash
python backend/scripts/sync_live_odds.py --provider macauslot --competition "World Cup" --date 2026-07-11
```

`PREDICT_REFRESH_LIVE_ODDS` is disabled by default so predictions do not block on an external website. Use the synchronization command from a scheduled job in production. The old random enrichment seeder is disabled; if it was previously used, run `python backend/scripts/purge_synthetic_enrichment.py` to remove only synthetic sources.

## Common API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service and database health |
| GET | `/api/competitions` | Competition listing |
| GET | `/api/teams` | Team search |
| GET | `/api/matches` | Match search |
| GET | `/api/coverage` | Data coverage information |
| POST | `/api/predict` | Match probabilities and score analysis |
| POST | `/api/backtest/run` | Model backtesting |
| POST | `/api/odds/analyze` | Market odds and model probability comparison |

Refer to the running `/docs` page for the complete and current API contract.

Prediction endpoints match aliases, Chinese names, spelling variations, and competition abbreviations against the real model state. Unsupported models fall back to the adaptive ensemble, invalid dates use the current date, and every adjustment is returned in `input_corrections`. Only inputs that cannot be mapped to any real team return candidate names; the system never substitutes a default Elo prediction. Identical home and away teams remain invalid. Missing enrichment data or odds is reported as unavailable instead of being filled with default odds, random injuries, fabricated lineups, or generated xG values.

## Configuration and Security

Copy `.env.example` and configure only the integrations you need. Paid providers, OAuth, email, and billing should remain disabled or empty by default. Never commit `.env`, API keys, OAuth secrets, webhook secrets, JWT secrets, or databases containing real user information.

Before production deployment:

- Set a unique `JWT_SECRET_KEY` of at least 32 characters; without one, the backend generates a temporary key that changes on restart
- Restrict frontend origins with `CORS_ORIGINS` and disable development-only settings
- Use HTTPS and persistent database storage
- Enable only correctly configured providers whose terms you comply with
- Revoke and rotate any credential that has appeared in Git history or public logs

Report security issues privately as described in [SECURITY.md](SECURITY.md).

## Tests and Quality Checks

```bash
python -m pytest backend/tests -q
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

GitHub Actions runs equivalent backend and frontend checks for pushes and pull requests.

## Data and Licensing

The repository's original source code is licensed under the MIT License. Data files, model inputs, and downloaded artifacts do not automatically inherit the source-code license and remain subject to their respective upstream terms.

Read [DATA_SOURCES.md](DATA_SOURCES.md) before publishing or redistributing data. Only commit datasets for which redistribution rights are clear.

## Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) first.

## License

[MIT](LICENSE) © 2026 Football Quant AI contributors
