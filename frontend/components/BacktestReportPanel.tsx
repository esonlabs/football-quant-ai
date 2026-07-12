"use client";

/**
 * 第五阶段：Markdown 回测报告展示。
 * 用 <pre> + pre-wrap 保证中文/表格不出现横向滚动条，
 * 并用基础正则把 # / ## / ### 转换成 heading，把 |...| 行转换成更美观的样式。
 *
 * 注意：这是一个轻量级渲染器，不引入 markdown 依赖。
 */
import { useMemo, useState } from "react";
import { Copy, FileText, Check } from "lucide-react";

interface BacktestReportPanelProps {
  markdown: string;
  disclaimer?: string;
}

export function BacktestReportPanel({ markdown, disclaimer }: BacktestReportPanelProps) {
  const [copied, setCopied] = useState(false);
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* noop */
    }
  };
  const rendered = useMemo(() => renderMarkdown(markdown), [markdown]);
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <div className="flex items-center justify-between border-b border-ink-700/50 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <p className="text-sm font-bold text-ink-100">回测报告 (Markdown)</p>
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="btn-secondary inline-flex items-center gap-1.5 text-[11px]"
        >
          {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? "已复制" : "复制"}
        </button>
      </div>
      <div className="max-h-[600px] overflow-y-auto px-5 py-4">
        <article className="prose-backtest text-[12.5px] leading-relaxed text-ink-200 font-medium">
          {rendered}
        </article>
      </div>
      {disclaimer ? (
        <div className="border-t border-amber-500/20 bg-amber-500/5 px-4 py-2.5 text-[11px] text-amber-300/85 leading-relaxed">
          <strong className="font-heading tracking-wider">风险提示：</strong>
          {disclaimer}
        </div>
      ) : null}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Lightweight Markdown renderer
// ---------------------------------------------------------------------------
type Block =
  | { kind: "h1" | "h2" | "h3"; text: string }
  | { kind: "p"; text: string }
  | { kind: "ul"; items: string[] }
  | { kind: "ol"; items: string[] }
  | { kind: "code"; text: string }
  | { kind: "hr" }
  | { kind: "quote"; text: string };

function parseMarkdown(md: string): Block[] {
  const lines = md.split(/\r?\n/);
  const out: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    if (line.startsWith("### ")) {
      out.push({ kind: "h3", text: line.slice(4).trim() });
      i++;
      continue;
    }
    if (line.startsWith("## ")) {
      out.push({ kind: "h2", text: line.slice(3).trim() });
      i++;
      continue;
    }
    if (line.startsWith("# ")) {
      out.push({ kind: "h1", text: line.slice(2).trim() });
      i++;
      continue;
    }
    if (line.trim() === "---") {
      out.push({ kind: "hr" });
      i++;
      continue;
    }
    if (line.startsWith(">")) {
      const text = line.replace(/^>\s?/, "");
      out.push({ kind: "quote", text });
      i++;
      continue;
    }
    if (line.startsWith("- ")) {
      const items: string[] = [];
      while (i < lines.length && lines[i].startsWith("- ")) {
        items.push(lines[i].slice(2).trim());
        i++;
      }
      out.push({ kind: "ul", items });
      continue;
    }
    if (/^\d+\.\s/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s/.test(lines[i])) {
        items.push(lines[i].replace(/^\d+\.\s/, "").trim());
        i++;
      }
      out.push({ kind: "ol", items });
      continue;
    }
    if (line.startsWith("|")) {
      // table — collect until non-table line
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        tableLines.push(lines[i]);
        i++;
      }
      out.push({ kind: "p", text: tableToText(tableLines) });
      continue;
    }
    out.push({ kind: "p", text: line.trim() });
    i++;
  }
  return out;
}

function tableToText(lines: string[]): string {
  // Keep the table as a block of monospace lines so the layout doesn't
  // break in narrow viewports.
  return lines
    .filter((l) => !/^\|\s*[-:|\s]+\|/.test(l)) // skip the | --- | --- | separator
    .map((l) => l.replace(/^\||\|$/g, "").trim())
    .join("\n");
}

function inline(text: string): React.ReactNode {
  // **bold**
  const parts: React.ReactNode[] = [];
  let i = 0;
  let last = 0;
  const re = /\*\*([^*]+)\*\*/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) {
      parts.push(text.slice(last, m.index));
    }
    parts.push(<strong key={i++} className="text-ink-100 font-bold">{m[1]}</strong>);
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}

function renderMarkdown(md: string): React.ReactNode {
  const blocks = parseMarkdown(md);
  return (
    <div className="space-y-3">
      {blocks.map((b, idx) => {
        if (b.kind === "h1") {
          return (
            <h1 key={idx} className="text-xl font-heading font-black text-ink-100 border-b border-ink-700/60 pb-2">
              {inline(b.text)}
            </h1>
          );
        }
        if (b.kind === "h2") {
          return (
            <h2 key={idx} className="text-base font-heading font-bold text-ink-100 mt-4 border-b border-ink-700/40 pb-1.5">
              {inline(b.text)}
            </h2>
          );
        }
        if (b.kind === "h3") {
          return (
            <h3 key={idx} className="text-sm font-heading font-bold text-ink-200 mt-3">
              {inline(b.text)}
            </h3>
          );
        }
        if (b.kind === "ul") {
          return (
            <ul key={idx} className="list-disc pl-5 space-y-1 text-ink-300">
              {b.items.map((it, k) => (
                <li key={k}>{inline(it)}</li>
              ))}
            </ul>
          );
        }
        if (b.kind === "ol") {
          return (
            <ol key={idx} className="list-decimal pl-5 space-y-1 text-ink-300">
              {b.items.map((it, k) => (
                <li key={k}>{inline(it)}</li>
              ))}
            </ol>
          );
        }
        if (b.kind === "quote") {
          return (
            <blockquote
              key={idx}
              className="rounded-r-md border-l-2 border-accent-home/45 bg-accent-home/5 pl-3 py-1.5 text-ink-200 text-[12px] leading-relaxed"
            >
              {inline(b.text)}
            </blockquote>
          );
        }
        if (b.kind === "hr") {
          return <hr key={idx} className="border-ink-700/50 my-2" />;
        }
        if (b.kind === "p") {
          // Detect tabular block (multiple lines with consistent separators)
          if (b.text.includes("|") || b.text.includes("\n")) {
            return (
              <pre
                key={idx}
                className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2 text-[11.5px] font-mono text-ink-200 overflow-x-auto whitespace-pre"
              >
                {b.text}
              </pre>
            );
          }
          return (
            <p key={idx} className="text-ink-300 leading-relaxed">
              {inline(b.text)}
            </p>
          );
        }
        return null;
      })}
    </div>
  );
}
