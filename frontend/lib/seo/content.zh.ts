/**
 * 指南 / 内容页 - 简体中文版
 *
 * 与 lib/seo/content.ts 平行，提供完整的中文指南内容。
 */

import { GuideArticle } from "./content";

export const GUIDES_ZH: GuideArticle[] = [
  {
    slug: "how-to-read-football-probabilities",
    title: "如何读懂足球比赛概率数字",
    description:
      "1X2 概率、模型置信度、概率与预测的差别——一份面向读者的实战指南。",
    category: "基础",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "足球概率的实际含义",
        body:
          "主胜概率为 0.62 是关于频率的陈述，而不是确定性。如果在相同的条件下将同一场比赛重赛 1000 次，主队将赢得其中的大约 620 次。剩下的 380 次将在平局和客胜之间分配。这个数字是模型信念的总结，而不是对下一场比赛的绝对保证。",
      },
      {
        heading: "概率与预测的区别",
        body:
          "在日常语言中，“预测”是一个单一的答案：谁会赢。但在建模中，预测是一个分布：即主胜、平局和客胜的概率。一个好的模型很少返回 0.99 的概率；它承认足球中固有的不确定性。",
      },
      {
        heading: "为什么模型之间会有分歧",
        body:
          "两个模型可能会对同一场比赛给出不同的概率。它们可能使用不同的特征、不同的历史时间窗口，或者对主场优势做出不同的假设。这种分歧是信息，而不是程序缺陷（bug）。它告诉你在数据的哪些部分，比赛的对阵情况是最模糊不清的。",
      },
      {
        heading: "如何在不过度信任的情况下使用概率",
        body:
          "将概率视为决策的一个输入，而不是决策本身。将其与模型无法看到的其他信息结合起来，例如战术背景、伤病情况和赛程密集度。随着新证据的出现，及时更新你的观点。",
      },
      {
        heading: "常见误区",
        body:
          "人们很容易将概率四舍五入为整数，并将结果视为事实。要抵制这种冲动。33% 的机会并不是“三分之一稳赢”，它就是三分之一的几率。始终保持小数位和不确定性可见。",
      },
    ],
    faq: [
      {
        q: "更高的概率是否总是更好？",
        a:
          "更高意味着更有可能，而不是更确定。0.9 的概率仍然意味着有十分之一的可能性会出现不同的结果。",
      },
      {
        q: "为什么原始市场的概率相加不等于 1？",
        a:
          "博彩公司的赔率包含抽水（利润率），因此原始隐含概率之和大于 1。对其进行归一化可以消除抽水。",
      },
    ],
    related: [
      { label: "隐含概率计算器", href: "/tools/implied-probability" },
      { label: "什么是 xG？", href: "/guides/what-is-expected-goals-xg" },
    ],
    cta: { label: "打开隐含概率计算器", href: "/tools/implied-probability" },
  },
  {
    slug: "what-is-expected-goals-xg",
    title: "什么是预期进球 (xG)",
    description:
      "xG 是什么、为什么有用、它不能告诉你什么。通俗讲解,无数学门槛。",
    category: "基础",
    readMinutes: 8,
    updated: "2026-04-01",
    sections: [
      {
        heading: "xG 背后的核心想法",
        body:
          "每一次射门都有其特征：与球门的距离、角度、射门身体部位、防守压力、助攻类型等。我们利用大量的历史样本训练逻辑回归或梯度提升模型，以估算具有这些特征的射门转化为进球的概率。这个概率就是该射门的 xG（预期进球）。",
      },
      {
        heading: "xG 是针对单次射门，而非单场比赛",
        body:
          "严格来说，一支球队在单场比赛中并没有一个单一的 xG 数值。它是该队在比赛中所有射门 xG 值的累加总和。这个总和有时被称为该场比赛的“球队总 xG”。",
      },
      {
        heading: "进球数与 xG 的对比",
        body:
          "如果一支球队在 1.2 xG 的情况下打进了 2 个球，说明它的进球表现超出了其射门质量。如果它在 2.1 xG 的情况下进了 0 个球，则说明表现不及预期。在较长的时间窗口内，进球数和 xG 会逐渐趋于收敛。",
      },
      {
        heading: "xG 无法捕捉到的因素",
        body:
          "xG 仅仅是一个射门质量的度量指标。它无法捕捉无球跑动定位、高位压迫、比赛进程阶段（比分状态）或心理压力。一个完善的模型需要比单纯的 xG 包含更多的维度。",
      },
      {
        heading: "我们如何使用 xG",
        body:
          "当数据提供商提供 xG 时，我们会将其融入到特征层中。当 xG 不可用时，我们的基础模型会依赖于实际进球数和基于 Elo 的球队实力，虽然信号相对较弱，但依然具有很高的参考价值。",
      },
    ],
    faq: [
      {
        q: "不同提供商的 xG 是一样的吗？",
        a:
          "不同。不同的提供商使用不同的模型、不同的特征集和不同的历史数据，因此同一脚射门在不同提供商那里的 xG 值可能会有所不同。",
      },
      {
        q: "高 xG 能保证进球吗？",
        a:
          "不能。高 xG 仅代表高质量的机会。能否转化成进球依然取决于射门技术、守门员表现以及随机性。",
      },
    ],
    related: [
      { label: "Poisson 比分计算器", href: "/tools/poisson-score-calculator" },
      { label: "Poisson 进球模型如何工作", href: "/guides/how-poisson-model-works-in-football" },
    ],
    cta: { label: "体验 Poisson 比分计算器", href: "/tools/poisson-score-calculator" },
  },
  {
    slug: "how-poisson-model-works-in-football",
    title: "Poisson 进球模型在足球中的工作原理",
    description:
      "用独立 Poisson 分布拟合球队进球数,并解释为什么它成为足球比分建模的事实基线。",
    category: "模型",
    readMinutes: 9,
    updated: "2026-04-01",
    sections: [
      {
        heading: "Poisson 分布",
        body:
          "Poisson（泊松）分布用于模拟在固定时间间隔内某事件发生的次数，前提是这些事件以恒定的速率独立发生。在足球中，它经常被用来模拟一支球队在比赛中的进球数。",
      },
      {
        heading: "估算进球速率",
        body:
          "如果一支球队在 38 场比赛中打进 60 个球，其平均进球速率为 60/38 ≈ 1.58 个球/场。一个更有用的进球速率估算方法是：用球队的进攻实力乘以联赛平均进球率，再乘以对手的防守实力（它会降低对手的预期进球数）。",
      },
      {
        heading: "从进球率到比分概率",
        body:
          "一旦你得到了主队和客队各自的进球速率，任意具体比分 (h, a) 的概率就是这两个独立泊松概率的乘积。然后，你可以将对应于主胜、平局或客胜的所有比分概率相加，从而得到 1X2 的最终概率。",
      },
      {
        heading: "局限性",
        body:
          "泊松模型假设进球是完全独立的。但在现实中，一张红牌会改变后续进球的速率。Dixon-Coles 模型对这种特定失效模式进行了修正：因为普通的泊松分布对低比分结果（如 0-0、1-0、0-1 和 1-1）的预测概率通常会略微偏低。",
      },
      {
        heading: "为什么它依然有用",
        body:
          "泊松模型计算速度极快、透明度高且极易调试。它是一个优秀的基准模型，也是向非技术读者解释预测模型工作原理的绝佳方式。",
      },
    ],
    faq: [
      {
        q: "Poisson 模型能预测出准确的比分吗？",
        a:
          "它为每个比分分配概率，但任何单一比分的概率都是很小的。该模型在预测 1X2（胜平负）概率方面比精确预测“比赛以 2-1 结束”要可靠得多。",
      },
      {
        q: "什么是 Dixon-Coles 模型？",
        a:
          "Dixon-Coles 是对泊松模型的一个微调修正，旨在更好地处理低比分结果。具体的公式请参考我们的词汇表条目。",
      },
    ],
    related: [
      { label: "Dixon-Coles 模型", href: "/tools/football-glossary/dixon-coles-model" },
      { label: "Poisson 计算器", href: "/tools/poisson-score-calculator" },
    ],
    cta: { label: "打开 Poisson 比分计算器", href: "/tools/poisson-score-calculator" },
  },
  {
    slug: "how-elo-ratings-work-in-football",
    title: "Elo 评分在足球中的工作原理",
    description:
      "时间衰减 Elo、主场加成,以及它如何与 Poisson 配合做概率集成。",
    category: "模型",
    readMinutes: 6,
    updated: "2026-04-01",
    sections: [
      {
        heading: "一句话解释 Elo",
        body:
          "每支球队都有一个评分。每场比赛后，双方的评分都会根据比赛结果以及由评分差距决定的预期结果进行更新。",
      },
      {
        heading: "预期得分",
        body:
          "如果 A 队的评分为 rating A，对手的评分为 rating B，那么 A 队的预期得分为 1 / (1 + 10^((B - A) / 400))。400 分的积分差距对应着 10 倍的预期胜率。",
      },
      {
        heading: "积分更新",
        body:
          "比赛结束后，评分会根据 K * (S - E) 进行调整，其中 S 是实际得分（赢球为 1，平局为 0.5，输球为 0），E 是预期得分。参数 K 控制着评分对最新比赛结果的反应灵敏度。",
      },
      {
        heading: "时间衰减",
        body:
          "在足球比赛中，近期的状态比历史久远的状态更具参考价值。我们应用了时间衰减机制，使得三年前的比赛对评分更新的影响远小于上周比赛的影响。",
      },
      {
        heading: "Elo 无法捕捉到的因素",
        body:
          "Elo 是一个相对指标。它无法直接告诉你一支球队会进多少个球。它也不会自动捕捉主场优势，主场优势需要作为一个单独的参数添加进来。",
      },
    ],
    faq: [
      {
        q: "Elo 评分越高就一定越好吗？",
        a:
          "较高的 Elo 评分意味着该队更有望击败较低 Elo 的对手。但这并不直接意味着该队净胜 2 球的概率会大于净胜 1 球的概率。",
      },
      {
        q: "为什么要使用时间衰减？",
        a:
          "最近的比赛比很久以前的比赛更具预测价值。时间衰减降低了那些不再具有代表性的旧比赛的影响力。",
      },
    ],
    related: [
      { label: "Elo 评分原理解释器", href: "/tools/elo-explainer" },
      { label: "概率校准", href: "/tools/football-glossary/calibration" },
    ],
    cta: { label: "体验 Elo 评分原理解释器", href: "/tools/elo-explainer" },
  },
  {
    slug: "how-to-understand-implied-probability",
    title: "如何理解隐含概率与市场抽水",
    description:
      "把十进制赔率反推为概率,并看清庄家抽水对模型比较的影响。",
    category: "基础",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "从赔率到概率",
        body:
          "十进制赔率可以反推为概率。例如，2.50 的赔率意味着 1 / 2.50 = 0.40，即 40% 的概率。",
      },
      {
        heading: "为什么原始概率之和会超过 100%",
        body:
          "一个典型的 1X2 市场有三个结果。原始概率之和通常为 1.05 或 1.07，而不是 1.00。超出的部分就是市场抽水，也称为利润率（overround）。",
      },
      {
        heading: "归一化概率",
        body:
          "将每个原始概率除以它们的总和，就可以得到一个相加等于 1 的概率分布。这就是去除抽水后的“真实”隐含概率。",
      },
      {
        heading: "这能告诉你什么",
        body:
          "抽水因博彩公司、市场和赛事而异。低抽水意味着市场竞争激烈，赔率效率高。高抽水意味着博彩公司提取了更大的份额，因此赔率的参考价值会降低。",
      },
    ],
    faq: [
      {
        q: "我应该使用原始概率还是归一化概率？",
        a:
          "在与你的模型进行比较时，归一化概率更接近公平概率。如果要了解价格的优惠程度，原始概率和抽水则更为重要。",
      },
    ],
    related: [
      { label: "隐含概率计算器", href: "/tools/implied-probability" },
      { label: "抽水计算器", href: "/tools/overround-calculator" },
    ],
    cta: { label: "打开隐含概率计算器", href: "/tools/implied-probability" },
  },
  {
    slug: "why-football-predictions-need-backtesting",
    title: "为什么足球预测必须做回测",
    description:
      "回测是连接模型与现实的关键环节,以及它为什么不能只看回测分数下结论。",
    category: "评估",
    readMinutes: 6,
    updated: "2026-04-01",
    sections: [
      {
        heading: "回测实际上在做什么",
        body:
          "回测是按照时间顺序遍历历史比赛。对于每场比赛，它仅使用在该比赛开始前可用的信息来产生预测。然后将该预测与实际结果进行对比。",
      },
      {
        heading: "为什么时间顺序至关重要",
        body:
          "如果你打乱比赛顺序进行随机切分，就会将未来的信息泄露给过去的预测。模型在训练集上看起来会异常完美，但真实的预测永远无法访问未来。",
      },
      {
        heading: "回测能告诉你什么，不能告诉你什么",
        body:
          "回测可以告诉你模型在历史样本中是否具有优势（edge）。但它无法保证该优势会持续存在。足球是高度动态且非平稳的：战术、规则和球员群体一直在发生变化。",
      },
      {
        heading: "需要关注的指标",
        body:
          "Brier 分数和对数损失（log loss）用于衡量概率校准度。投资回报率（ROI）用于衡量盈利能力。最大回撤（drawdown）用于衡量最糟糕的连续亏损情况。单一指标都是片面的，你需要多维度的综合考量。",
      },
    ],
    faq: [
      {
        q: "回测 ROI 为正是否能保证未来的盈利？",
        a:
          "不能。历史表现不代表未来结果，尤其是当市场也在根据你所使用的相同数据进行调整和进化时。",
      },
    ],
    related: [
      { label: "回测工作区", href: "/backtest" },
      { label: "概率校准", href: "/tools/football-glossary/calibration" },
    ],
    cta: { label: "打开回测工作区", href: "/backtest" },
  },
  {
    slug: "how-to-avoid-data-leakage-in-sports-modeling",
    title: "体育建模中如何避免数据泄漏",
    description:
      "数据泄漏是回测结果好看、实盘效果差的常见原因。一份排雷清单。",
    category: "流程",
    readMinutes: 8,
    updated: "2026-04-01",
    sections: [
      {
        heading: "数据泄漏的具体表现",
        body:
          "如果一个模型使用了“过去 5 场比赛的进球数”，但计算时却包含了正在预测的当前这场比赛，那么它在训练数据上的表现会极好，但在实盘中必然失败。解决办法很简单：严格定义预测发生的时间戳，仅提取该时间戳之前的特征数据。",
      },
      {
        heading: "基于时间的切分",
        body:
          "千万不要在时间序列数据上进行随机的训练/测试集切分。必须使用时间顺序切分：在日期 T 之前的比赛上进行训练，在 T+1 到 T+V 的比赛上进行验证，在 T+V+1 之后的比赛上进行测试。",
      },
      {
        heading: "警惕滚动特征",
        body:
          "滚动均值和 Elo 评分更新极易发生泄漏。务必确保在重新计算这些特征时，只使用严格在预测时间戳之前发生的事件。",
      },
      {
        heading: "记录你的流水线步骤",
        body:
          "如果同事无法仅凭文档复现你的回测结果，说明该流水线是脆弱的。记录每一次数据快照的时间戳。",
      },
    ],
    faq: [
      {
        q: "为什么数据泄漏很难被发现？",
        a:
          "因为模型依然可以正常训练，只是它是在包含答案的数据上进行训练。其准确率指标会显得极高，但模型并没有真正学到任何有预测性的规律。",
      },
    ],
    related: [
      { label: "回测", href: "/tools/football-glossary/backtesting" },
      { label: "概率校准", href: "/tools/football-glossary/calibration" },
    ],
    cta: { label: "打开回测工作区", href: "/backtest" },
  },
  {
    slug: "football-model-calibration-explained",
    title: "足球模型概率校准详解",
    description:
      "什么是概率校准、为什么它和准确率不一样，以及如何用温度缩放和 Platt scaling 校准模型。",
    category: "评估",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "一句话解释校准",
        body:
          "如果模型在所有预测主胜概率为 60% 的比赛中，主队实际获胜的比例大约是 60%，那么该模型就是校准良好的。",
      },
      {
        heading: "如何看懂校准曲线图",
        body:
          "横轴是预测概率，纵轴是实际观察到的频率。对角线上的点代表完美校准。对角线之上的点意味着模型过于保守；对角线之下的点表示模型过于激进。",
      },
      {
        heading: "为什么校准至关重要",
        body:
          "一个总是预测强队胜率为 99% 的模型可能会猜对大部分比赛，但它的概率数值对于决策是毫无用处的。良好的校准是让概率数值值得信赖的前提。",
      },
      {
        heading: "如何改善校准",
        body:
          "常用技术包括 Platt 缩放（Platt scaling）、保序回归（isotonic regression）以及分联赛重校准。我们在特征层中应用了精细的分联赛微调。",
      },
    ],
    faq: [
      {
        q: "模型是否可能准确但校准很差？",
        a:
          "是的。强队可能实际赢下了 70% 的比赛，而模型却总是给出 95% 的胜率。虽然胜负方向猜对了，但概率数值是严重失准的。",
      },
    ],
    related: [
      { label: "Brier 分数", href: "/tools/football-glossary/brier-score" },
      { label: "对数损失 (Log Loss)", href: "/tools/football-glossary/log-loss" },
    ],
    cta: { label: "打开回测报告", href: "/backtest" },
  },
];
