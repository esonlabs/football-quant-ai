import { AlertTriangle, BookOpen, Database, LineChart, Server, CheckCircle2 } from "lucide-react";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";

export default function AboutPage() {
  return (
    <div className="space-y-6 animate-fade-in-up">
      <header className="space-y-1">
        <h1 className="font-heading text-2xl font-extrabold text-ink-100">关于项目</h1>
        <p className="text-sm text-ink-400 font-medium">
          Football Quant AI 是一个开源、可复现的足球量化数据工程与建模预测项目，涵盖数据清洗、概率分析和 Next.js 仪表盘。
        </p>
      </header>

      <RiskDisclaimer />

      {/* Data Source */}
      <section className="card p-6 border-ink-700/50 bg-ink-850/70 shadow-glass">
        <h2 className="flex items-center gap-2.5 font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-3">
          <Database className="h-4.5 w-4.5 text-accent-homeGlow" /> 核心数据源
        </h2>
        <ul className="mt-4 list-disc space-y-2 pl-5 text-xs text-ink-400 font-medium leading-relaxed">
          <li>
            <span className="text-ink-200 font-bold">世界杯赛事</span>：集成{" "}
            <code className="text-accent-homeGlow bg-indigo-950/40 px-1 py-0.5 rounded border border-indigo-500/10">openfootball/worldcup.json</code> 规范定义、本地官方解析仓库及 2026 美加墨世界杯维基百科子日程，提供精确匹配。
          </li>
          <li>
            <span className="text-ink-200 font-bold">五大联赛赛事</span>：提取自{" "}
            <code className="text-accent-homeGlow bg-indigo-950/40 px-1 py-0.5 rounded border border-indigo-500/10">football-data.co.uk</code> 历史大盘数据（涵盖英超、西甲、意甲、德甲、法甲等），完全非商业用途。
          </li>
          <li>
            <span className="text-ink-200 font-bold">纯净无爬虫</span>：系统完全依靠公开数据集或免登数据文件进行加工，<span className="text-ink-100 font-semibold underline decoration-accent-home decoration-2 underline-offset-2">不包含</span> 任何对抗反爬或爬取非公开 API 的行为。
          </li>
        </ul>
      </section>

      {/* Model Breakdown */}
      <section className="card p-6 border-ink-700/50 bg-ink-850/70 shadow-glass">
        <h2 className="flex items-center gap-2.5 font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-3">
          <LineChart className="h-4.5 w-4.5 text-accent-homeGlow" /> 底层集成量化模型
        </h2>
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="card-soft p-4 border-ink-700/60 hover:border-indigo-500/25 transition-all">
            <p className="label text-accent-homeGlow mb-1.5">Elo 滚动积分</p>
            <p className="text-xs text-ink-400 font-medium leading-relaxed">
              基于历届比赛记录计算两队实时的 Elo 实力评级。默认主场强度加成 +60 ELO，根据分差推导平局率分布。
            </p>
          </div>
          <div className="card-soft p-4 border-ink-700/60 hover:border-amber-500/25 transition-all">
            <p className="label text-accent-drawGlow mb-1.5">Poisson 泊松分布</p>
            <p className="text-xs text-ink-400 font-medium leading-relaxed">
              利用 Maher 与 Dixon 的双泊松公式拟合。分别评估两队在联赛阶段的 attack 与 defense 指数，并附加 α=20 衰减系数以防止过度拟合。
            </p>
          </div>
          <div className="card-soft p-4 border-ink-700/60 hover:border-rose-500/25 transition-all">
            <p className="label text-accent-awayGlow mb-1.5">Dixon-Coles 修正</p>
            <p className="text-xs text-ink-400 font-medium leading-relaxed">
              调用 <code>penaltyblog</code> 进行复杂极大似然估计。当拟合样本不足时，自动回退到 Poisson 辅以静态低得分修正参数（ρ = -0.1）。
            </p>
          </div>
        </div>
        <p className="mt-4 text-xs text-ink-400 font-medium leading-relaxed">
          集成加权规则：默认配比为 <span className="text-ink-200 font-bold">Elo 0.30 / Poisson 0.35 / Dixon-Coles 0.35</span>。若 DC 模型未成功进行最大似然收敛而触发兜底逻辑，其比重将退化至 0.15 并自适应重新归一化。
        </p>
      </section>

      {/* Free Data Limit */}
      <section className="card p-6 border-ink-700/50 bg-ink-850/70 shadow-glass">
        <h2 className="flex items-center gap-2.5 font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-3">
          <AlertTriangle className="h-4.5 w-4.5 text-accent-drawGlow" /> 免费公开数据限制
        </h2>
        <div className="mt-4 overflow-hidden rounded-xl border border-ink-700/60 bg-ink-950/20">
          <table className="min-w-full text-xs">
            <thead>
              <tr className="bg-ink-900/40">
                <th className="table-th w-1/4">统计项</th>
                <th className="table-th w-1/4 text-center">覆盖状态</th>
                <th className="table-th">细节与来源</th>
              </tr>
            </thead>
            <tbody>
              {[
                ["历史比分 / 终场赛果", "✓ 完整覆盖", "openfootball (世界杯) + football-data.co.uk (五大联赛)"],
                [
                  "射门 / 角球 / 红黄牌",
                  "△ 近二十年数据较全",
                  "1990-2000 早期赛季数据字段大面积缺失",
                ],
                ["历史盘口与平均赔率", "✓ 覆盖较全", "收集 B365、Pinnacle 等主流博彩公司历史赔率"],
                [
                  "预期进球 (xG)",
                  "△ 仅包含近年数据",
                  "football-data.co.uk 2020+ 年份开始录入",
                ],
                [
                  "伤停名单 / 首发阵容",
                  "✗ 未覆盖",
                  "免费公开源无法提供，需接入专业级体育 API 接口",
                ],
                [
                  "2026 世界杯赛果",
                  "待比赛",
                  "由于比赛尚未举行，将统一标记为 scheduled_no_result",
                ],
              ].map((row, idx) => (
                <tr key={row[0]} className="border-t border-ink-700/40 hover:bg-ink-800/20 transition-colors">
                  <td className="table-td font-semibold text-ink-200">{row[0]}</td>
                  <td className="table-td text-center">
                    <span className={[
                      "badge border",
                      row[1].includes("✓") ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/20" :
                      row[1].includes("△") ? "bg-amber-500/15 text-amber-400 border-amber-500/20" :
                      row[1].includes("✗") ? "bg-rose-500/15 text-rose-400 border-rose-500/20" : "bg-ink-800/40 text-ink-400 border-ink-700/40"
                    ].join(" ")}>
                      {row[1]}
                    </span>
                  </td>
                  <td className="table-td text-ink-400 font-medium">{row[2]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 text-xs text-ink-400 leading-relaxed font-medium">
          <p>
            如果量化要求需要对球员名单、实时出场阵容、动态伤停情报进行更优建模，建议考虑拓展以下付费商业源：
          </p>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {["API-Football", "SportMonks", "StatsBomb", "Opta", "Wyscout"].map((tag) => (
              <span key={tag} className="badge bg-ink-950 border border-ink-700 text-ink-300">
                {tag}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Deployment */}
      <section className="card p-6 border-ink-700/50 bg-ink-850/70 shadow-glass">
        <h2 className="flex items-center gap-2.5 font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-3">
          <Server className="h-4.5 w-4.5 text-accent-homeGlow" /> 系统架构与部署环境
        </h2>
        <ul className="mt-4 list-disc space-y-2.5 pl-5 text-xs text-ink-400 font-medium leading-relaxed">
          <li>
            <span className="text-ink-200 font-bold">后端服务</span>：基于 FastAPI / Python 构建，可快捷地部署在 Render、Railway、Fly.io 或阿里云等容器计算云上。
          </li>
          <li>
            <span className="text-ink-200 font-bold">前端界面</span>：构建于 Next.js App Router (React)，并支持一键部署到 Vercel。在打包时可通过环境变量 <code className="text-accent-homeGlow bg-indigo-950/40 px-1 py-0.5 rounded border border-indigo-500/10">NEXT_PUBLIC_API_BASE_URL</code> 声明你的 FastAPI 域名。
          </li>
          <li>
            <span className="text-ink-200 font-bold">轻量数据库</span>：数据库在本地以轻量的 SQLite 单文件 <code className="text-accent-homeGlow bg-indigo-950/40 px-1 py-0.5 rounded border border-indigo-500/10">data/football_quant_ai.sqlite</code> 进行持久化。建议部署时利用云主机挂载云硬盘或配置持久盘（Render Persistent Disk），以确保存档安全。
          </li>
        </ul>
      </section>

      {/* Roadmap */}
      <section className="card p-6 border-ink-700/50 bg-ink-850/70 shadow-glass">
        <h2 className="flex items-center gap-2.5 font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-3">
          <BookOpen className="h-4.5 w-4.5 text-indigo-400" /> 项目演化路线图
        </h2>
        <div className="mt-4 space-y-3">
          {[
            { step: "阶段一：基础数据工程", desc: "原始数据清洗、结构化转换、Sqlite 生成", status: "done" },
            { step: "阶段二：FastAPI 算法核心", desc: "实现 Elo、Poisson、Dixon-Coles 极大似然估计及集成运算", status: "done" },
            { step: "阶段三：Next.js 高级可视化前端", desc: "构建现代化 Dashboard 界面，概率条与 KPI 仪表图集成", status: "current" },
            { step: "阶段四：特征工程拓展", desc: "融入滚球平均指标、ELO 胜负时间权重衰减算子", status: "pending" },
            { step: "阶段五：量化回测与概率校验", desc: "校验历史比赛拟合概率偏差，利用 Brier Score 指标矫正赔率偏差", status: "pending" },
            { step: "阶段六：高阶商业源接入", desc: "对接 StatsBomb、Opta 等提供事件级别及首发球员建模", status: "pending" },
          ].map((item, idx) => (
            <div key={item.step} className="flex items-start gap-3 text-xs">
              <div className="mt-0.5">
                {item.status === "done" && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                {item.status === "current" && (
                  <div className="h-4 w-4 rounded-full border-2 border-accent-home flex items-center justify-center shrink-0">
                    <div className="h-1.5 w-1.5 rounded-full bg-accent-homeGlow animate-ping" />
                  </div>
                )}
                {item.status === "pending" && <div className="h-4 w-4 rounded-full border border-ink-700 shrink-0" />}
              </div>
              <div>
                <p className={[
                  "font-bold",
                  item.status === "done" ? "text-ink-400 line-through decoration-ink-700 decoration-1" :
                  item.status === "current" ? "text-accent-homeGlow text-sm font-extrabold" : "text-ink-300"
                ].join(" ")}>
                  {item.step}
                </p>
                <p className="text-[11px] text-ink-500 font-medium mt-0.5">{item.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
