# Football Quant AI

[简体中文](README.md) | [English](README_EN.md)

一个本地优先、可复现的足球数据工程与概率分析平台。项目包含数据采集与清洗、SQLite 数据层、Elo / Poisson / Dixon-Coles 自适应集成模型、FastAPI 后端，以及 Next.js 可视化前端。

> 本项目输出仅用于数据分析、研究与教学，不构成投注或财务建议。模型无法保证未来比赛结果。

## 核心能力

- 统一处理世界杯与欧洲主要联赛的公开比赛数据
- 使用 Elo、Poisson、Dixon-Coles 与自适应集成模型生成胜/平/负概率
- 提供比分分布、模型拆解、数据覆盖率、回测和赔率价值分析
- 支持伤停、阵容、xG 与实时赔率等可选 Provider；缺失字段保持为空，不伪造数据
- FastAPI OpenAPI 接口与 Next.js 14 响应式 Web 界面
- 可选的账号、配额、报告、管理后台、OAuth 和计费集成

## 技术栈

- 后端：Python 3.10+、FastAPI、SQLAlchemy、pandas、scikit-learn
- 模型：Elo、Poisson、Dixon-Coles、概率校准、自适应集成
- 前端：Next.js 14、React 18、TypeScript、Tailwind CSS、Recharts
- 存储：开发环境默认 SQLite；生产环境可扩展为 PostgreSQL

## 项目结构

```text
football-quant-ai/
├── backend/
│   ├── app/              # API、模型、服务、Provider 与数据访问
│   ├── scripts/          # 数据管道、回测、导入和报告脚本
│   ├── tests/            # 后端测试
│   └── main.py           # FastAPI 入口
├── frontend/
│   ├── app/              # Next.js App Router 页面
│   ├── components/       # UI 组件
│   └── lib/              # API、类型、SEO 与计算工具
├── data/
│   ├── raw/              # 原始数据（部分内容不纳入 Git）
│   ├── processed/        # 清洗后的可复现数据产物
│   └── templates/        # 手工导入模板
├── .env.example          # 配置模板，不含密钥
└── DATA_SOURCES.md       # 数据来源与许可边界
```

## 快速开始

### 1. 后端

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m pip install -r backend/requirements-dev.txt
copy .env.example .env  # Windows；macOS/Linux 使用 cp
cd backend
python -m uvicorn main:app --reload
```

后端默认运行在 `http://127.0.0.1:8000`，交互式 API 文档位于 `/docs`。

### 2. 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认运行在 `http://localhost:3000`。如后端地址不同，请设置 `NEXT_PUBLIC_API_BASE_URL`。

### 3. 数据管道（可选）

在仓库根目录运行：

```bash
python backend/scripts/run_all_pipeline.py
```

已有处理后数据、只想重建数据库时：

```bash
python backend/scripts/run_all_pipeline.py --skip-fetch
```

管道不会补造上游没有提供的字段。网络或解析失败会写入覆盖率报告，而不会静默生成虚假值。

### 更新真实预测状态

将 2026 世界杯更新到公开来源中最新的已确认赛果（不会推测尚未结束的比赛）：

```bash
python backend/scripts/update_worldcup_2026_results.py
```

脚本会校验完整的 104 场赛程，原子更新 SQLite 与两份比赛 CSV，并在写库前自动创建数据库备份。点球大战目前保留 120 分钟结束时的比分；尚未确认的场次继续保留为待赛状态。

数据更新后依次重建特征和模型状态：

```bash
python backend/scripts/build_features.py
python backend/scripts/export_model_state.py
```

同步已配置的真实赔率 Provider：

```bash
python backend/scripts/sync_live_odds.py --provider macauslot --competition "World Cup" --date 2026-07-11
```

`PREDICT_REFRESH_LIVE_ODDS` 默认关闭，避免每次预测都阻塞等待外部网站。生产环境建议通过定时任务调用同步脚本。旧版随机增强数据脚本已禁用；如曾运行过，可执行 `python backend/scripts/purge_synthetic_enrichment.py` 精确清理模拟来源。

## 常用 API

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/health` | 服务与数据库健康检查 |
| GET | `/api/competitions` | 赛事列表 |
| GET | `/api/teams` | 球队查询 |
| GET | `/api/matches` | 比赛查询 |
| GET | `/api/coverage` | 数据覆盖率 |
| POST | `/api/predict` | 胜平负概率与比分分析 |
| POST | `/api/backtest/run` | 模型回测 |
| POST | `/api/odds/analyze` | 赔率与模型概率比较 |

完整接口以运行时 `/docs` 为准。

预测接口会根据真实模型状态自动匹配球队别名、中文名、拼写偏差和赛事简称；未知模型自动使用自适应集成，无效日期自动使用当天，并在响应的 `input_corrections` 中列出全部调整。只有完全无法映射到真实球队时才返回候选名称，不会用默认 Elo 冒充预测。相同主客队仍会被视为无效比赛。增强数据或赔率不可用时会明确返回缺失状态，不会用默认赔率、随机伤停、虚构阵容或随机 xG 填充。

## 配置与安全

复制 `.env.example` 后按需配置。所有付费 Provider、OAuth、邮件和计费集成默认都应保持关闭或空值。不要提交 `.env`、API 密钥、OAuth Secret、Webhook Secret、JWT Secret 或真实用户数据库。

生产部署前至少需要：

- 使用至少 32 个字符的 `JWT_SECRET_KEY`；未配置时后端只生成重启即失效的临时密钥
- 通过 `CORS_ORIGINS` 限制允许的前端来源并关闭调试配置
- 使用持久化数据库与 HTTPS
- 只启用已配置且符合其服务条款的 Provider
- 轮换任何曾经进入提交历史或公开日志的密钥

安全问题请按 [SECURITY.md](SECURITY.md) 私下报告。

## 测试与质量检查

```bash
python -m pytest backend/tests -q
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

GitHub Actions 会在推送和 Pull Request 时运行同类检查。

## 数据与许可

仓库代码使用 MIT License。数据文件、模型输入和抓取结果不自动继承代码许可证，仍受各上游条款约束。公开仓库前请阅读 [DATA_SOURCES.md](DATA_SOURCES.md)，并只提交有明确再分发权的数据。

## 参与贡献

欢迎提交 Issue 和 Pull Request。请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## License

[MIT](LICENSE) © 2026 Football Quant AI contributors
