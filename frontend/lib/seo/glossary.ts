/**
 * 足球术语词典 (glossary)
 *
 * 原创总结,不复制外部文章。每个 term 至少包含:
 *  - slug
 *  - title
 *  - category
 *  - summary (1-2 句)
 *  - why (为什么重要)
 *  - formula (可选,纯文本)
 *  - usage (在 Football Quant AI 中如何使用)
 *  - risk (风险说明)
 *  - related (相关工具 / 指南 slug)
 */

export interface GlossaryTerm {
  slug: string;
  title: string;
  category:
    | "metric"
    | "model"
    | "market"
    | "evaluation"
    | "strategy"
    | "football";
  summary: string;
  why: string;
  formula?: string;
  usage: string;
  risk: string;
  related: string[]; // glossary slug or guide slug
}

export const GLOSSARY: GlossaryTerm[] = [
  {
    slug: "expected-goals-xg",
    title: "Expected Goals (xG)",
    category: "metric",
    summary:
      "A statistical estimate of the quality of a shot, expressed as the probability that it will result in a goal.",
    why:
      "xG helps separate shot volume from shot quality. Two teams can have the same number of shots but very different expected outcomes.",
    formula: "xG of shot = P(shot becomes goal | shot features)",
    usage:
      "We aggregate xG in our enrichment layer when the underlying provider exposes shot-level data. The base model falls back to scored goals when xG is not available.",
    risk:
      "xG is not a guarantee. A team with high xG can still lose if finishing is poor or the goalkeeper has an above-average day.",
    related: ["poisson-model", "calibration", "elo-rating"],
  },
  {
    slug: "expected-threat-xt",
    title: "Expected Threat (xT)",
    category: "metric",
    summary:
      "A pitch-control based metric that estimates the probability that a given action will lead to a goal within the next few actions.",
    why:
      "xT adds value to actions beyond shots, such as progressive passes and carries into dangerous zones.",
    formula: "xT(action) = sum over zones of (P(shot | action) * xG(shot))",
    usage:
      "xT is not yet integrated in the production model. We track it for future feature engineering work.",
    risk:
      "xT estimates depend on event-level data and assumptions that may not generalise across leagues or eras.",
    related: ["expected-goals-xg", "poisson-model"],
  },
  {
    slug: "elo-rating",
    title: "Elo Rating",
    category: "model",
    summary:
      "A relative skill rating where each match updates both teams' ratings based on the result and the rating gap.",
    why:
      "Elo gives a single number per team that reflects recent form and opponent strength without manual weight tuning.",
    formula:
      "E_new = E_old + K * (S - 1 / (1 + 10^((E_opp - E_self) / 400)))",
    usage:
      "We use a time-decayed Elo variant in the ensemble. The base rating is seeded from the league average and updated as matches are processed.",
    risk:
      "Elo is a relative metric, not an absolute one. It tells you who is likely better, not by how much in goals.",
    related: ["poisson-model", "dixon-coles-model", "home-advantage"],
  },
  {
    slug: "poisson-model",
    title: "Poisson Model",
    category: "model",
    summary:
      "A statistical model that assumes each team's number of goals follows a Poisson distribution with a rate determined by attack and defence strength.",
    why:
      "Poisson is a simple, well-understood baseline that produces reasonable match outcome probabilities with very few parameters.",
    formula: "P(k goals) = e^(-lambda) * lambda^k / k!",
    usage:
      "We use Poisson as one component of the ensemble. It is also exposed as a free interactive calculator on the tools page.",
    risk:
      "Poisson assumes independence between goals, which is not strictly true. It tends to underweight low-scoring draws in some leagues.",
    related: ["dixon-coles-model", "elo-rating", "calibration"],
  },
  {
    slug: "dixon-coles-model",
    title: "Dixon-Coles Model",
    category: "model",
    summary:
      "An extension of the bivariate Poisson model that adjusts the probability of low-scoring outcomes to better match observed football data.",
    why:
      "Dixon-Coles fixes a known weakness of vanilla Poisson: the joint distribution of (home goals, away goals) under-predicts 0-0, 1-0, 0-1 and 1-1.",
    formula:
      "P(H=a, A=b) = tau(a, b, lambda, mu, rho) * P_poisson(a; lambda) * P_poisson(b; mu)",
    usage:
      "We integrate the penaltyblog implementation when available, with a static tau fallback so the API never returns null.",
    risk:
      "Dixon-Coles still assumes independent team strengths. It does not model momentum, fatigue or red cards.",
    related: ["poisson-model", "elo-rating", "calibration"],
  },
  {
    slug: "implied-probability",
    title: "Implied Probability",
    category: "market",
    summary:
      "The probability of an outcome as implied by bookmaker decimal odds, before removing the market margin.",
    why:
      "Implied probability is the reference point for value analysis. You compare your model's probability against it.",
    formula: "raw_implied = 1 / decimal_odds",
    usage:
      "We expose a free calculator that converts decimal odds to raw and normalised implied probability and reports the overround.",
    risk:
      "Bookmaker odds are not pure probabilities. They include a margin and may shift with sentiment as well as information.",
    related: ["overround", "expected-value-ev", "kelly-criterion"],
  },
  {
    slug: "overround",
    title: "Overround (Market Margin)",
    category: "market",
    summary:
      "The sum of raw implied probabilities across all outcomes on a market. Anything above 1.0 represents the market margin.",
    why:
      "Overround is a quick check on how much margin the bookmaker is keeping. A lower overround means the market is more efficient.",
    formula: "overround = sum(1 / odds_i) - 1",
    usage:
      "We surface overround in the implied probability calculator and the odds analysis page.",
    risk:
      "A small overround does not mean the prices are accurate. It only means the margin is small.",
    related: ["implied-probability", "expected-value-ev"],
  },
  {
    slug: "expected-value-ev",
    title: "Expected Value (EV)",
    category: "strategy",
    summary:
      "The theoretical average return per unit staked if the same decision were repeated many times under identical probabilities.",
    why:
      "EV is the standard way to compare a model's probability with a bookmaker's price.",
    formula: "EV = model_probability * decimal_odds - 1",
    usage:
      "We compute EV in the odds analysis API and in a free standalone calculator.",
    risk:
      "EV is a long-run average, not a forecast for the next match. A positive EV bet can still lose.",
    related: ["kelly-criterion", "implied-probability"],
  },
  {
    slug: "kelly-criterion",
    title: "Kelly Criterion",
    category: "strategy",
    summary:
      "A formula for the theoretically optimal bet size that maximises the long-run growth rate of a bankroll given an edge.",
    why:
      "Kelly gives a principled answer to 'how much should I risk' once you believe you have a positive EV edge.",
    formula:
      "kelly = (b * p - q) / b, where b = odds - 1, p = model prob, q = 1 - p",
    usage:
      "We expose a Kelly calculator that supports fractional Kelly and a maximum exposure cap.",
    risk:
      "Full Kelly is aggressive and assumes perfect probability estimates. Most practitioners use fractional Kelly (e.g. 0.25x to 0.5x).",
    related: ["expected-value-ev", "calibration"],
  },
  {
    slug: "brier-score",
    title: "Brier Score",
    category: "evaluation",
    summary:
      "The mean squared error between predicted probabilities and actual outcomes. Lower is better.",
    why:
      "Brier score is a direct measure of how well calibrated a probability model is.",
    formula: "Brier = mean((p_i - o_i)^2)",
    usage:
      "We report Brier score in backtest metrics.",
    risk:
      "A model can have a good Brier score and still be a poor betting model if its edge is in the wrong direction.",
    related: ["log-loss", "calibration"],
  },
  {
    slug: "log-loss",
    title: "Log Loss",
    category: "evaluation",
    summary:
      "The negative log of the predicted probability of the actual outcome. Lower is better.",
    why:
      "Log loss heavily penalises confident wrong predictions, so it is a good measure of how honest a model is.",
    formula: "LogLoss = -mean(log(p_actual))",
    usage:
      "We report log loss in backtest metrics alongside Brier score.",
    risk:
      "Log loss can be dominated by a small number of very confident wrong predictions.",
    related: ["brier-score", "calibration"],
  },
  {
    slug: "calibration",
    title: "Calibration",
    category: "evaluation",
    summary:
      "The agreement between predicted probabilities and observed outcome frequencies across probability buckets.",
    why:
      "A well-calibrated model that says 60% will, in the long run, be right about 60% of the time.",
    formula: "Compare predicted p with observed frequency per bucket",
    usage:
      "We render a calibration chart in the backtest report and apply post-hoc adjustments in the ensemble.",
    risk:
      "Past calibration does not guarantee future calibration, especially in small samples.",
    related: ["brier-score", "log-loss", "backtesting"],
  },
  {
    slug: "backtesting",
    title: "Backtesting",
    category: "strategy",
    summary:
      "Running a model on historical matches to estimate how it would have performed in a defined time window.",
    why:
      "Backtest results give a sense of expected performance under similar conditions, though they are not a guarantee.",
    formula: "Iterate over historical matches with strict time-based splits",
    usage:
      "We provide a backtest endpoint and a UI workspace that supports time-decayed Elo, rolling features and the full ensemble.",
    risk:
      "Backtest results can overstate future performance if features leak across the time split or if the data is not stationary.",
    related: ["calibration", "brier-score"],
  },
  {
    slug: "home-advantage",
    title: "Home Advantage",
    category: "football",
    summary:
      "The empirical observation that home teams win more often than away teams, even after controlling for team strength.",
    why:
      "Home advantage is a meaningful part of any football model and shifts by league and era.",
    formula: "Often modelled as an additive constant on expected goals",
    usage:
      "We estimate home advantage per league and apply it to both Elo and Poisson-based components.",
    risk:
      "Home advantage is not constant. It can be reduced by rule changes, refereeing styles or stadium factors.",
    related: ["elo-rating", "poisson-model"],
  },
  {
    slug: "clean-sheet",
    title: "Clean Sheet",
    category: "football",
    summary:
      "A match in which a team concedes zero goals.",
    why:
      "Clean sheet rate is a useful summary of defensive consistency.",
    formula: "Count(matches where goals conceded = 0) / total matches",
    usage:
      "We surface clean sheet percentages in team detail pages where data permits.",
    risk:
      "A clean sheet depends on the opponent's attack quality as well as the defending team's skill.",
    related: ["poisson-model", "expected-goals-xg"],
  },
  {
    slug: "shot-conversion-rate",
    title: "Shot Conversion Rate",
    category: "metric",
    summary:
      "The share of shots that result in a goal.",
    why:
      "Conversion is volatile over short windows. It stabilises over a season.",
    formula: "goals / shots",
    usage:
      "We display conversion alongside goals in team summaries.",
    risk:
      "Conversion depends on shot quality. A team taking only high-xG shots will naturally convert more often.",
    related: ["expected-goals-xg", "poisson-model"],
  },
];

export function findTerm(slug: string): GlossaryTerm | undefined {
  return GLOSSARY.find((t) => t.slug === slug);
}
