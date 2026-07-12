/**
 * 禁用词检查 (中英文)
 *
 * 业务模块在硬编码文案中就不应使用禁用词，本工具用于：
 * - 开发模式下 dev tools 报警
 * - 用户输入/导出前的兜底审查
 *
 * 注意：业务模块是文案来源，scrub 只是兜底。
 */

export const FORBIDDEN_WORDS: string[] = [
  "稳赚",
  "必中",
  "包红",
  "跟单",
  "重仓",
  "下注",
  "梭哈",
  "带单",
  "收米",
  "稳赢",
  "必胜",
  "guaranteed win",
  "sure bet",
  "lock pick",
  "risk-free profit",
  "bet now",
  "best bet",
  "must bet",
];

const REPLACEMENTS: Record<string, string> = {
  稳赚: "数据分析参考",
  必中: "理论信号",
  包红: "概率研究",
  跟单: "参考信号",
  重仓: "大额资金暴露",
  下注: "数据研究",
  梭哈: "极端资金暴露",
  带单: "参考信号",
  收米: "理论收益",
  稳赢: "稳定信号",
  必胜: "理论命中",
  "guaranteed win": "data analysis reference",
  "sure bet": "probability reference",
  "lock pick": "value reference",
  "risk-free profit": "theoretical edge",
  "bet now": "explore the analysis",
  "best bet": "data reference",
  "must bet": "probability research",
};

export function hasForbidden(text: string | null | undefined): boolean {
  if (!text) return false;
  const lower = text.toLowerCase();
  return FORBIDDEN_WORDS.some((w) => lower.includes(w.toLowerCase()));
}

export function scrub(text: string): string {
  if (!text) return text || "";
  let out = text;
  for (const w of FORBIDDEN_WORDS) {
    const re = new RegExp(escapeRegExp(w), "gi");
    if (re.test(out)) {
      out = out.replace(re, REPLACEMENTS[w] || "数据分析参考");
    }
  }
  return out;
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export const DISCLAIMER_TEXT =
  "本系统所有结果仅为数据分析参考，不构成投注建议、投资建议或任何保证性结果。" +
  "历史回测表现不代表未来比赛一定命中。" +
  "第三方数据可能存在延迟、缺失或错误，请谨慎理解所有分析结果。";

export const DISCLAIMER_TEXT_EN =
  "All outputs are provided for football data research and educational analysis. " +
  "They are not betting advice, investment advice, or any form of guaranteed result. " +
  "Historical backtest performance does not imply future match outcomes. " +
  "Third-party data may be delayed, incomplete, or contain errors. " +
  "Use your own judgment and the applicable laws in your jurisdiction.";
