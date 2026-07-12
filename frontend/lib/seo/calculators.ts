/**
 * 计算器纯函数
 *
 * 工具页调用,不依赖后端,输入校验完整、错误信息清晰。
 */

export interface ImpliedResult {
  raw: number[];
  normalised: number[];
  overround: number; // 0.05 = 5%
  margin: number; // same as overround
  sum: number;
}

export function impliedProbability(
  homeOdds: number,
  drawOdds: number,
  awayOdds: number,
): ImpliedResult | { error: string } {
  if (
    !Number.isFinite(homeOdds) ||
    !Number.isFinite(drawOdds) ||
    !Number.isFinite(awayOdds)
  ) {
    return { error: "All three odds must be valid numbers." };
  }
  if (homeOdds <= 1 || drawOdds <= 1 || awayOdds <= 1) {
    return { error: "Decimal odds must be greater than 1.00." };
  }
  const raw = [1 / homeOdds, 1 / drawOdds, 1 / awayOdds];
  const sum = raw[0] + raw[1] + raw[2];
  const overround = sum - 1;
  const normalised = raw.map((r) => r / sum);
  return {
    raw,
    normalised,
    overround,
    margin: overround,
    sum,
  };
}

export interface EVResult {
  ev: number;
  evPercent: number;
  positive: boolean;
}

export function expectedValue(
  modelProb: number,
  decimalOdds: number,
): EVResult | { error: string } {
  if (!Number.isFinite(modelProb) || !Number.isFinite(decimalOdds)) {
    return { error: "Probability and odds must be valid numbers." };
  }
  if (modelProb < 0 || modelProb > 1) {
    return { error: "Probability must be between 0 and 1." };
  }
  if (decimalOdds <= 1) {
    return { error: "Decimal odds must be greater than 1.00." };
  }
  const ev = modelProb * decimalOdds - 1;
  return {
    ev,
    evPercent: ev * 100,
    positive: ev > 0,
  };
}

export interface KellyResult {
  rawKelly: number;
  fractionalKelly: number;
  capped: number;
  riskLevel: "low" | "medium" | "high" | "n/a";
  edge: number;
}

export function kelly(
  prob: number,
  decimalOdds: number,
  fraction = 0.25,
  maxExposure = 0.1,
): KellyResult | { error: string } {
  if (!Number.isFinite(prob) || !Number.isFinite(decimalOdds)) {
    return { error: "Probability and odds must be valid numbers." };
  }
  if (prob < 0 || prob > 1) {
    return { error: "Probability must be between 0 and 1." };
  }
  if (decimalOdds <= 1) {
    return { error: "Decimal odds must be greater than 1.00." };
  }
  if (fraction <= 0 || fraction > 1) {
    return { error: "Fractional Kelly multiplier must be between 0 and 1." };
  }
  if (maxExposure <= 0 || maxExposure > 1) {
    return { error: "Maximum exposure must be between 0 and 1." };
  }
  const b = decimalOdds - 1;
  const p = prob;
  const q = 1 - p;
  const raw = (b * p - q) / b;
  const frac = raw * fraction;
  const capped = Math.max(0, Math.min(frac, maxExposure));
  const risk: KellyResult["riskLevel"] =
    raw <= 0 ? "n/a" : capped > 0.05 ? "high" : capped > 0.02 ? "medium" : "low";
  return {
    rawKelly: raw,
    fractionalKelly: frac,
    capped,
    riskLevel: risk,
    edge: b * p - q,
  };
}

export interface EloExplain {
  expectedHome: number;
  expectedAway: number;
  ratingDiff: number;
  homeAdvantage: number;
}

export function eloExpected(
  homeRating: number,
  awayRating: number,
  homeAdvantage = 100,
): EloExplain | { error: string } {
  if (
    !Number.isFinite(homeRating) ||
    !Number.isFinite(awayRating) ||
    !Number.isFinite(homeAdvantage)
  ) {
    return { error: "Ratings and home advantage must be valid numbers." };
  }
  const adjHome = homeRating + homeAdvantage;
  const expHome = 1 / (1 + Math.pow(10, (awayRating - adjHome) / 400));
  return {
    expectedHome: expHome,
    expectedAway: 1 - expHome,
    ratingDiff: adjHome - awayRating,
    homeAdvantage,
  };
}

export interface PoissonMatrix {
  matrix: number[][]; // [home][away], 0..max
  homeWin: number;
  draw: number;
  awayWin: number;
  top5: { score: string; prob: number }[];
}

function factorial(n: number): number {
  let r = 1;
  for (let i = 2; i <= n; i++) r *= i;
  return r;
}

function poissonPmf(k: number, lambda: number): number {
  if (lambda <= 0) return k === 0 ? 1 : 0;
  return (Math.exp(-lambda) * Math.pow(lambda, k)) / factorial(k);
}

export function poissonScoreMatrix(
  homeLambda: number,
  awayLambda: number,
  maxGoals = 6,
): PoissonMatrix | { error: string } {
  if (!Number.isFinite(homeLambda) || !Number.isFinite(awayLambda)) {
    return { error: "Expected goals must be valid numbers." };
  }
  if (homeLambda < 0 || awayLambda < 0) {
    return { error: "Expected goals cannot be negative." };
  }
  if (maxGoals < 1 || maxGoals > 10) {
    return { error: "Max goals must be between 1 and 10." };
  }
  const matrix: number[][] = [];
  let homeWin = 0;
  let draw = 0;
  let awayWin = 0;
  for (let h = 0; h <= maxGoals; h++) {
    const row: number[] = [];
    for (let a = 0; a <= maxGoals; a++) {
      const p = poissonPmf(h, homeLambda) * poissonPmf(a, awayLambda);
      row.push(p);
      if (h > a) homeWin += p;
      else if (h === a) draw += p;
      else awayWin += p;
    }
    matrix.push(row);
  }
  const all: { score: string; prob: number }[] = [];
  for (let h = 0; h <= maxGoals; h++) {
    for (let a = 0; a <= maxGoals; a++) {
      all.push({ score: `${h}-${a}`, prob: matrix[h][a] });
    }
  }
  all.sort((x, y) => y.prob - x.prob);
  return {
    matrix,
    homeWin,
    draw,
    awayWin,
    top5: all.slice(0, 5),
  };
}
