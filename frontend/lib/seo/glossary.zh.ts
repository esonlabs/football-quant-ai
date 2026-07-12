/**
 * 足球术语词典 (glossary) - 简体中文
 *
 * 原创总结,不复制外部文章。键名结构与 lib/seo/glossary.ts (en) 保持一致。
 */

export type Locale = "en" | "zh";

export interface GlossaryTermZh {
  slug: string;
  title: string;
  category: string;
  summary: string;
  why: string;
  formula?: string;
  usage: string;
  risk: string;
  related: string[];
}

export const GLOSSARY_ZH: GlossaryTermZh[] = [
  {
    slug: "expected-goals-xg",
    title: "预期进球 (xG)",
    category: "指标",
    summary: "对射门质量的统计估计,表示该次射门转化为进球的概率。",
    why: "xG 能把射门数量与射门质量区分开。射门数相同的两支球队,实际威胁可能天差地别。",
    formula: "xG(单次射门) = P(射门转化为进球 | 射门特征)",
    usage: "当底层数据源提供射门级数据时,我们在增广层聚合 xG;基础模型在 xG 不可用时回退到进球数。",
    risk: "xG 不是保证。xG 高的球队仍可能因临场终结差或对方门将超水平发挥而输球。",
    related: ["poisson-model", "calibration", "elo-rating"],
  },
  {
    slug: "poisson-model",
    title: "Poisson 进球模型",
    category: "模型",
    summary: "一种把两队进球数分别建模为独立 Poisson 分布的概率模型。",
    why: "Poisson 是足球比分概率建模的事实基线:数学简洁、可解释,且在小样本下也能给出合理结果。",
    formula: "P(主队进 k 球) = Poisson(k; λ_home),P(客队进 j 球) = Poisson(j; λ_away)",
    usage: "我们用各队进攻 / 防守强度估计 λ,再叠加 Dixon-Coles 低分修正处理 0-0 / 1-0 / 0-1 偏高的问题。",
    risk: "Poisson 假设独立,这会高估大比分、忽略红牌、逆转等结构性事件。",
    related: ["dixon-coles", "expected-goals-xg", "calibration"],
  },
  {
    slug: "dixon-coles",
    title: "Dixon-Coles 修正",
    category: "模型",
    summary: "对 Poisson 模型的低分(0-0、1-0、0-1)做相关性修正的小幅调整。",
    why: "真实比赛中,0-0 / 1-0 / 0-1 的频率与独立 Poisson 预测有系统性偏差。Dixon-Coles 用一个 ρ 参数修正这种偏差。",
    formula: "P(0,0) / P(1,0) / P(0,1) / P(1,1) 关联项 × exp(-ρ * 残差)",
    usage: "我们使用 penaltyblog 等库做 Dixon-Coles 极大似然拟合,在样本不足时回退到 Poisson。",
    risk: "Dixon-Coles 只修正低分,没有考虑失球间的强相关,因此仍需要用回测验证。",
    related: ["poisson-model", "brier-score", "calibration"],
  },
  {
    slug: "elo-rating",
    title: "Elo 评分",
    category: "模型",
    summary: "一个不断更新的球队实力评分,根据比赛结果上下浮动。",
    why: "Elo 简单、可解释、随时间演进,是 Elo / Poisson / Dixon-Coles 集成中的关键一环。",
    formula: "E_new = E_old + K × (实际结果 − 期望结果)",
    usage: "我们使用时间衰减 Elo,主场加成约 +60 分。Elo 单独不能给出 1X2,但可作为集成权重。",
    risk: "Elo 对失球不敏感,需要配合 Poisson 一起使用。",
    related: ["home-advantage", "poisson-model"],
  },
  {
    slug: "implied-probability",
    title: "隐含概率",
    category: "市场",
    summary: "由十进制赔率反推出的概率,反映市场对该结果的看法。",
    why: "比较模型概率与市场隐含概率,可以直接看到模型是否认为某选项被市场低估。",
    formula: "P_raw = 1 / 十进制赔率;P_fair = P_raw / Σ(P_raw)",
    usage: "在赔率价值分析页中,我们同时展示原始和归一化的隐含概率。",
    risk: "市场隐含概率包含庄家抽水(vig / overround),需先归一化再与模型对比。",
    related: ["overround", "expected-value", "kelly-criterion"],
  },
  {
    slug: "overround",
    title: "抽水 (Overround)",
    category: "市场",
    summary: "三项赔率隐含概率之和超出 1 的部分,代表庄家利润。",
    why: "高抽水市场(超过 12%)意味着市场效率较低,分析风险增大。",
    formula: "Overround = Σ(1 / 赔率_i) − 1",
    usage: "赔率价值页用此指标提示市场水位是否处于安全区间。",
    risk: "低抽水(约 0.5% 以下)有时来自 Pinnacle 等低水盘,套利者需另设风险预算。",
    related: ["implied-probability", "expected-value"],
  },
  {
    slug: "expected-value",
    title: "期望值 (EV)",
    category: "市场",
    summary: "在给定模型概率与赔率下,单次下注的长期平均回报。",
    why: "EV > 0 是长期不亏损的最低门槛,Edge 则是模型相对市场的额外价值。",
    formula: "EV = 模型概率 × 赔率 − 1",
    usage: "赔率价值页为每个方向(主 / 平 / 客)分别计算 EV,并给出 Edge 等级。",
    risk: "EV > 0 不代表该赛果一定会出现;它只是长期平均意义上的数学期望。",
    related: ["implied-probability", "kelly-criterion", "edge"],
  },
  {
    slug: "edge",
    title: "Edge (优势)",
    category: "市场",
    summary: "模型概率超出归一化市场隐含概率的部分。",
    why: "Edge 是相对市场的额外价值;EV 是绝对收益。两者关系:Edge = 模型概率 − 市场归一化概率。",
    formula: "Edge = 模型概率 − 市场归一化概率",
    usage: "赔率价值页在每个方向上分别给出 Edge,并据此评定价值信号等级。",
    risk: "Edge 不考虑赔率水平:同样的 5% Edge,1.5 赔率与 5.0 赔率的实际 EV 差距很大。",
    related: ["expected-value", "implied-probability"],
  },
  {
    slug: "kelly-criterion",
    title: "Kelly 准则",
    category: "策略",
    summary: "一种基于胜率与赔率推导「理论最优仓位」的方法。",
    why: "在已知优势的前提下,Kelly 给出资金增长最大化的仓位。但真实市场有滑点和风险,因此常用 1/4 Kelly 或 1/8 Kelly。",
    formula: "f* = (bp − q) / b,其中 b = 赔率 − 1, p = 胜率, q = 1 − p",
    usage: "赔率价值页在用户配置 Kelly 分数与最大暴露后,给出每个方向的参考仓位。",
    risk: "Kelly 假设每次都能以公平赔率成交,无滑点、无亏损上限。实战应留出安全边际。",
    related: ["expected-value", "edge"],
  },
  {
    slug: "brier-score",
    title: "Brier 分数",
    category: "评估",
    summary: "预测概率与实际结果(0/1)之间均方误差,越低越好。",
    why: "Brier 是衡量概率校准的常用指标,数值范围 [0, 1],足球模型常在 0.20 ~ 0.24 之间。",
    formula: "Brier = (1/N) Σ (预测概率 − 实际结果)^2",
    usage: "回测页按模型分别计算 Brier、Log Loss 与 ECE,作为综合排名参考。",
    risk: "Brier 对极端概率(0.99 / 0.01)很敏感,容易被罕见事件大幅拉高。",
    related: ["log-loss", "calibration", "ece"],
  },
  {
    slug: "log-loss",
    title: "对数损失 (Log Loss)",
    category: "评估",
    summary: "对预测概率取负对数,越低越好。",
    why: "Log Loss 对概率偏离真实结果的程度施加指数级惩罚,因此比 Brier 更在意「是否敢于给出 0.99 这样的高置信度」。",
    formula: "LogLoss = −(1/N) Σ [y log(p) + (1−y) log(1−p)]",
    usage: "回测页用它作为模型对比的主要排序指标。",
    risk: "Log Loss 对极端概率惩罚过重,小样本下可能误导。",
    related: ["brier-score", "calibration"],
  },
  {
    slug: "calibration",
    title: "概率校准",
    category: "评估",
    summary: "预测概率与实际频率的一致程度。",
    why: "一个说「我有 70% 把握」的模型,如果长期准确率仅 60%,就是过度自信。校准图和 ECE 都是衡量手段。",
    formula: "ECE = Σ (桶内样本数 / 总数) × |桶内平均置信度 − 桶内实际命中率|",
    usage: "回测页按模型分别绘制校准图,并提供校准前后的 Log Loss / Brier 对比。",
    risk: "校准后的模型短期命中率未必提升,只是长期频率更贴近置信度。",
    related: ["brier-score", "log-loss", "ece"],
  },
  {
    slug: "ece",
    title: "期望校准误差 (ECE)",
    category: "评估",
    summary: "把预测概率分桶后,各桶平均置信度与实际命中率差的加权平均。",
    why: "ECE 把「校准」压缩为单一数字,方便对比多个模型。",
    formula: "ECE = Σ (n_b / N) × |avg_conf_b − actual_rate_b|",
    usage: "回测页以 ECE 衡量校准质量,数值越接近 0 越好。",
    risk: "分桶数与边界选择会影响 ECE,需结合校准图一起看。",
    related: ["calibration", "brier-score"],
  },
  {
    slug: "backtest",
    title: "回测",
    category: "策略",
    summary: "在历史已结束的比赛上模拟模型,验证其真实表现。",
    why: "回测是连接模型与现实的最重要环节,但前提是**时间序列切割**且**不偷看未来**。",
    formula: "对每场比赛,只用该日期之前的数据生成预测,与实际结果比较。",
    usage: "回测页对每个模型输出 Brier / Log Loss / ECE / 准确率 / 命中率等指标。",
    risk: "若特征在时间切割上泄漏,或数据非平稳,回测结果会高估未来表现。",
    related: ["calibration", "brier-score"],
  },
  {
    slug: "home-advantage",
    title: "主场优势",
    category: "足球",
    summary: "经验观察:主队即使实力相当,也往往胜率更高。",
    why: "主场优势是任何足球模型的重要组成部分,且会随联赛与时代而变化。",
    formula: "通常建模为对期望进球的常数加成",
    usage: "我们按联赛分别估计主场优势,并同时用于 Elo 与 Poisson 组件。",
    risk: "主场优势并非恒定,可能受规则变更、裁判风格或球场因素影响。",
    related: ["elo-rating", "poisson-model"],
  },
  {
    slug: "clean-sheet",
    title: "零封 (Clean Sheet)",
    category: "足球",
    summary: "球队在单场比赛中失球为零。",
    why: "零封率是衡量防守稳定性的有用指标。",
    formula: "零封率 = 失球为 0 的比赛数 / 总比赛数",
    usage: "在数据允许的球队详情页中,我们会展示零封率。",
    risk: "零封不仅取决于本队防守,也取决于对方进攻质量。",
    related: ["poisson-model", "expected-goals-xg"],
  },
  {
    slug: "shot-conversion-rate",
    title: "射门转化率",
    category: "指标",
    summary: "射门中转化为进球的比例。",
    why: "短期看射门转化率波动很大,整个赛季后会稳定下来。",
    formula: "射门转化率 = 进球数 / 射门数",
    usage: "在球队概览中与进球数一同展示。",
    risk: "射门转化率依赖射门质量。仅打高 xG 射门的球队自然会转化率更高。",
    related: ["expected-goals-xg", "poisson-model"],
  },
];

export function findTermZh(slug: string): GlossaryTermZh | undefined {
  return GLOSSARY_ZH.find((t) => t.slug === slug);
}
