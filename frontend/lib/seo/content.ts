/**
 * 指南 / 内容页
 *
 * 原创短文,800-1500 词左右。
 * 明确:不承诺结果 / 不诱导赌博 / 强调数据研究。
 */

export interface GuideArticle {
  slug: string;
  title: string;
  description: string;
  category: string;
  readMinutes: number;
  updated: string; // ISO date
  sections: { heading: string; body: string }[];
  faq: { q: string; a: string }[];
  related: { label: string; href: string }[];
  cta: { label: string; href: string };
}

export const GUIDES: GuideArticle[] = [
  {
    slug: "how-to-read-football-probabilities",
    title: "How to Read Football Match Probability Numbers",
    description:
      "A practical guide to interpreting 1X2 probabilities, model confidence and the difference between probability and prediction.",
    category: "fundamentals",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "What a football probability actually means",
        body:
          "A probability of 0.62 for the home win is a statement about frequency, not certainty. If you replayed the same fixture 1000 times under the same conditions, the home team would win around 620 of them. The remaining 380 would be split between draws and away wins. The number is a summary of the model's belief, not a guarantee for the next match.",
      },
      {
        heading: "Probability versus prediction",
        body:
          "In everyday language, a 'prediction' is a single answer: who wins. In modelling, the prediction is a distribution: a probability for home, draw and away. A good model rarely returns a probability of 0.99; it acknowledges the genuine uncertainty in football.",
      },
      {
        heading: "Why models can disagree",
        body:
          "Two models can give different probabilities for the same match. They may use different features, different historical windows or different assumptions about home advantage. That disagreement is information, not a bug. It tells you which parts of the matchup the data is most ambiguous about.",
      },
      {
        heading: "How to use probabilities without over-trusting them",
        body:
          "Treat probabilities as one input into a decision, not the decision itself. Combine them with information the model does not see, such as tactical context, injuries and fixture congestion. Update your view as new evidence arrives.",
      },
      {
        heading: "Common pitfalls",
        body:
          "It is tempting to round probabilities to whole numbers and treat the result as a fact. Resist that. A 33% chance is not 'a 1 in 3 lock'. It is a 1 in 3 chance. Always keep the decimal places and the uncertainty visible.",
      },
    ],
    faq: [
      {
        q: "Is a higher probability always better?",
        a: "Higher means more likely, not more certain. A probability of 0.9 still implies 1 in 10 outcomes that are different.",
      },
      {
        q: "Why are probabilities not adding up to 1 in raw markets?",
        a: "Bookmaker odds include a margin, so raw implied probabilities sum to more than 1. Normalising them removes the margin.",
      },
    ],
    related: [
      { label: "Implied Probability Calculator", href: "/tools/implied-probability" },
      { label: "What is xG?", href: "/guides/what-is-expected-goals-xg" },
    ],
    cta: { label: "Open the Implied Probability Calculator", href: "/tools/implied-probability" },
  },
  {
    slug: "what-is-expected-goals-xg",
    title: "What is Expected Goals (xG) in Football?",
    description:
      "An accessible explanation of xG, where it comes from, what it measures and how analysts use it alongside scored goals.",
    category: "fundamentals",
    readMinutes: 8,
    updated: "2026-04-01",
    sections: [
      {
        heading: "The idea behind xG",
        body:
          "Every shot has features: distance to goal, angle, body part, defensive pressure, the assist type. A logistic regression or gradient boosting model is trained on a large historical sample to estimate the probability that a shot with those features becomes a goal. That probability is the shot's xG.",
      },
      {
        heading: "xG is per shot, not per match",
        body:
          "A team does not have one xG number per match in a strict sense. It has a sum of xG values across all the shots it took. The total is sometimes called 'team xG' for that match.",
      },
      {
        heading: "Goals versus xG",
        body:
          "If a team scores 2 goals from 1.2 xG, it has outperformed its shot quality. If it scores 0 from 2.1 xG, it has underperformed. Over a long window, scoring and xG converge.",
      },
      {
        heading: "What xG does not capture",
        body:
          "xG is a shot-quality metric. It does not capture off-ball positioning, pressing, game state or psychological pressure. A complete model needs more than just xG.",
      },
      {
        heading: "How we use xG",
        body:
          "When an enrichment provider supplies xG, we fold it into the feature layer. When xG is not available, our base model relies on scored goals and Elo-derived team strength, which is a weaker but still informative signal.",
      },
    ],
    faq: [
      {
        q: "Is xG the same across providers?",
        a: "No. Different providers use different models, different feature sets and different historical data, so the same shot can have different xG values across providers.",
      },
      {
        q: "Does high xG guarantee goals?",
        a: "No. High xG means high quality chances. Conversion is still subject to finishing skill, goalkeeping and randomness.",
      },
    ],
    related: [
      { label: "Poisson Score Calculator", href: "/tools/poisson-score-calculator" },
      { label: "How the Poisson Model Works", href: "/guides/how-poisson-model-works-in-football" },
    ],
    cta: { label: "Try the Poisson Score Calculator", href: "/tools/poisson-score-calculator" },
  },
  {
    slug: "how-poisson-model-works-in-football",
    title: "How the Poisson Model Works in Football",
    description:
      "From the Poisson distribution to per-team attack and defence ratings, a clear walkthrough of one of the simplest football models.",
    category: "models",
    readMinutes: 9,
    updated: "2026-04-01",
    sections: [
      {
        heading: "The Poisson distribution",
        body:
          "The Poisson distribution models the number of times an event happens in a fixed interval, when events happen independently at a constant rate. In football, it is often used to model the number of goals a team will score.",
      },
      {
        heading: "Estimating the rate",
        body:
          "If a team plays 38 matches and scores 60 goals, its average rate is 60/38 ≈ 1.58 goals per match. A more useful rate is attack strength times league average, with a separate defence strength that reduces the opponent's expected goals.",
      },
      {
        heading: "From rates to scorelines",
        body:
          "Once you have a rate for the home team and a rate for the away team, the probability of any scoreline (h, a) is the product of two independent Poisson probabilities. You can then sum over the scorelines that correspond to a home win, draw or away win to get the 1X2 probabilities.",
      },
      {
        heading: "Limitations",
        body:
          "Poisson assumes goals are independent. In reality, a red card changes the rate of subsequent goals. Dixon-Coles adjusts for one specific failure mode: low-scoring outcomes like 0-0, 1-0, 0-1 and 1-1 are slightly under-predicted by vanilla Poisson.",
      },
      {
        heading: "Why it is still useful",
        body:
          "Poisson is fast, transparent and easy to debug. It is a good baseline and a good way to communicate how a model works to non-technical readers.",
      },
    ],
    faq: [
      {
        q: "Can Poisson predict exact scorelines?",
        a: "It assigns probabilities to each scoreline, but the probability of any single scoreline is small. The model is more reliable for 1X2 than for predicting 'the match ends 2-1'.",
      },
      {
        q: "What is Dixon-Coles?",
        a: "Dixon-Coles is a small adjustment to Poisson that better handles low-scoring outcomes. See our glossary entry for the formula.",
      },
    ],
    related: [
      { label: "Dixon-Coles Model", href: "/tools/football-glossary/dixon-coles-model" },
      { label: "Poisson Calculator", href: "/tools/poisson-score-calculator" },
    ],
    cta: { label: "Open the Poisson Score Calculator", href: "/tools/poisson-score-calculator" },
  },
  {
    slug: "how-elo-ratings-work-in-football",
    title: "How Elo Ratings Work in Football",
    description:
      "From the original chess formula to time-decayed football ratings, an explanation of one of the most resilient team-strength metrics.",
    category: "models",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "Elo in one sentence",
        body:
          "Each team has a rating. After every match, both ratings are updated based on the result and the expected result given the rating gap.",
      },
      {
        heading: "The expected score",
        body:
          "If a team has rating A and the opponent has rating B, the expected score for A is 1 / (1 + 10^((B - A) / 400)). A 400-point gap corresponds to a 10x expected win rate.",
      },
      {
        heading: "The update",
        body:
          "After a match, the rating moves by K * (S - E), where S is the actual score (1 for win, 0.5 for draw, 0 for loss) and E is the expected score. K controls how reactive the rating is.",
      },
      {
        heading: "Time decay",
        body:
          "In football, recent form matters more than ancient form. We apply a time decay so that a match three years ago updates the rating much less than a match last week.",
      },
      {
        heading: "What Elo does not capture",
        body:
          "Elo is a relative metric. It does not tell you how many goals a team will score. It also does not capture home advantage automatically; we add it as a separate parameter.",
      },
    ],
    faq: [
      {
        q: "Is higher Elo always better?",
        a: "Higher Elo means the team is expected to beat a lower-Elo team. It does not directly mean the team is more likely to win by 2 goals than by 1.",
      },
      {
        q: "Why use time decay?",
        a: "Recent matches are more predictive than old ones. Time decay reduces the influence of matches that are no longer representative.",
      },
    ],
    related: [
      { label: "Elo Explainer Tool", href: "/tools/elo-explainer" },
      { label: "Calibration", href: "/tools/football-glossary/calibration" },
    ],
    cta: { label: "Try the Elo Explainer", href: "/tools/elo-explainer" },
  },
  {
    slug: "how-to-understand-implied-probability",
    title: "How to Understand Implied Probability",
    description:
      "How to read bookmaker odds as probabilities, the role of the overround and why raw and normalised probabilities differ.",
    category: "fundamentals",
    readMinutes: 6,
    updated: "2026-04-01",
    sections: [
      {
        heading: "From odds to probability",
        body:
          "Decimal odds invert to a probability. 2.50 means 1 / 2.50 = 0.40, or 40%.",
      },
      {
        heading: "Why raw probabilities exceed 100%",
        body:
          "A typical 1X2 market has three outcomes. The raw probabilities usually sum to 1.05 or 1.07, not 1.00. The extra amount is the market margin, also called the overround.",
      },
      {
        heading: "Normalising the probabilities",
        body:
          "Dividing each raw probability by the sum gives a probability distribution that adds to 1. This is the 'true' implied probability after removing margin.",
      },
      {
        heading: "What this tells you",
        body:
          "Overround varies by bookmaker, market and event. A low overround means the market is competitive. A high overround means the bookmaker is taking a larger cut, so the prices are less informative.",
      },
    ],
    faq: [
      {
        q: "Should I use raw or normalised probability?",
        a: "For comparison with your model, normalised probability is closer to a fair probability. For understanding how generous a price is, the raw probability and the overround matter more.",
      },
    ],
    related: [
      { label: "Implied Probability Calculator", href: "/tools/implied-probability" },
      { label: "Overround Calculator", href: "/tools/overround-calculator" },
    ],
    cta: { label: "Open the Implied Probability Calculator", href: "/tools/implied-probability" },
  },
  {
    slug: "why-football-predictions-need-backtesting",
    title: "Why Football Predictions Need Backtesting",
    description:
      "A backtest is not a guarantee, but it is the most honest way to estimate how a model would have performed.",
    category: "evaluation",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "What a backtest actually does",
        body:
          "A backtest walks through historical matches in chronological order. For each match, it produces a prediction using only information that would have been available before the match was played. It then compares that prediction to the actual outcome.",
      },
      {
        heading: "Why chronological order matters",
        body:
          "If you shuffle matches, you leak future information into past predictions. The model looks unrealistically good. Real predictions never have access to the future.",
      },
      {
        heading: "What backtests can and cannot tell you",
        body:
          "A backtest can tell you whether the model has any edge in the historical sample. It cannot tell you whether that edge will persist. Football is non-stationary: tactics, rules and player populations change.",
      },
      {
        heading: "Metrics to look at",
        body:
          "Brier score and log loss measure calibration. Return-on-investment (ROI) measures profitability. Drawdown measures the worst losing streak. None of these alone is sufficient; you want a balanced view.",
      },
    ],
    faq: [
      {
        q: "Is positive backtest ROI a guarantee of future profit?",
        a: "No. Past performance is not a guarantee of future results, especially in a market that may be adapting to the same data you are using.",
      },
    ],
    related: [
      { label: "Backtest Workspace", href: "/backtest" },
      { label: "Calibration", href: "/tools/football-glossary/calibration" },
    ],
    cta: { label: "Open the Backtest Workspace", href: "/backtest" },
  },
  {
    slug: "how-to-avoid-data-leakage-in-sports-modeling",
    title: "How to Avoid Data Leakage in Sports Modelling",
    description:
      "Practical ways to make sure your football model never accidentally uses information from after the match it is trying to predict.",
    category: "process",
    readMinutes: 6,
    updated: "2026-04-01",
    sections: [
      {
        heading: "What data leakage looks like",
        body:
          "A model that uses 'goals scored in the last 5 matches' but includes the match being predicted looks great on training data and fails in production. The fix is mechanical: define the prediction time, then slice features only from data strictly before that time.",
      },
      {
        heading: "Time-based splits",
        body:
          "Never use random train/test splits on time-series data. Use chronological splits: train on matches up to date T, validate on matches from T+1 to T+V, test on matches from T+V+1 onwards.",
      },
      {
        heading: "Watch out for rolling features",
        body:
          "Rolling averages and Elo updates are easy to leak. Always recompute the feature using only events strictly before the prediction timestamp.",
      },
      {
        heading: "Document your pipeline",
        body:
          "If a colleague cannot reproduce a backtest result from the documentation alone, the pipeline is fragile. Document the time of every snapshot.",
      },
    ],
    faq: [
      {
        q: "Why is leakage hard to spot?",
        a: "Because the model still trains. It just trains on data that contains the answer. The accuracy is high, but the model is not actually learning anything predictive.",
      },
    ],
    related: [
      { label: "Backtesting", href: "/tools/football-glossary/backtesting" },
      { label: "Calibration", href: "/tools/football-glossary/calibration" },
    ],
    cta: { label: "Open the Backtest Workspace", href: "/backtest" },
  },
  {
    slug: "football-model-calibration-explained",
    title: "Football Model Calibration Explained",
    description:
      "What calibration is, why it matters and how to read a calibration plot without fooling yourself.",
    category: "evaluation",
    readMinutes: 7,
    updated: "2026-04-01",
    sections: [
      {
        heading: "Calibration in one sentence",
        body:
          "A model is well calibrated if, among all matches where it predicted a 60% home win, roughly 60% were actually home wins.",
      },
      {
        heading: "Reading a calibration plot",
        body:
          "The x-axis is the predicted probability, the y-axis is the observed frequency. Points on the diagonal are perfectly calibrated. Points above the diagonal mean the model is too conservative; below, it is too aggressive.",
      },
      {
        heading: "Why calibration matters",
        body:
          "A model that always predicts 0.99 for the favourite will get most matches right, but its probabilities are useless for decision-making. Calibration is what makes probabilities trustworthy.",
      },
      {
        heading: "How to improve calibration",
        body:
          "Common techniques include Platt scaling, isotonic regression and per-league recalibration. We apply a small per-league adjustment in the feature layer.",
      },
    ],
    faq: [
      {
        q: "Can a model be accurate but poorly calibrated?",
        a: "Yes. The favourite can win 70% of the time while the model always says 95%. The picks look right; the probabilities do not.",
      },
    ],
    related: [
      { label: "Brier Score", href: "/tools/football-glossary/brier-score" },
      { label: "Log Loss", href: "/tools/football-glossary/log-loss" },
    ],
    cta: { label: "Open the Backtest Report", href: "/backtest" },
  },
];

export function findGuide(slug: string): GuideArticle | undefined {
  return GUIDES.find((g) => g.slug === slug);
}
