"use client";

/**
 * 价值报告展示（轻量 Markdown 渲染，与 BacktestReportPanel 类似）。
 */
import { useMemo, useState } from "react";
import { Copy, FileText, Check } from "lucide-react";

interface ValueReportPanelProps {
  markdown: string;
  disclaimer?: string;
}

export function ValueReportPanel({ markdown, disclaimer }: ValueReportPanelProps) {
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
          <p className="text-sm font-bold text-ink-100">赔率价值分析报告 (Markdown)</p>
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
        <article className="text-[12.5px] leading-relaxed text-ink-200 font-medium space-y-3">
          {rendered}
        </article>
      </div>
      {disclaimer ? (
        <div className="border-t border-rose-500/20 bg-rose-500/5 px-4 py-2.5 text-[11px] text-rose-200/85 leading-relaxed">
          <strong className="font-heading tracking-wider">风险提示：</strong>
          {disclaimer}
        </div>
      ) : null}
    </div>
  );
}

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
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        tableLines.push(lines[i]);
        i++;
      }
      out.push({ kind: "p", text: tableLines
        .filter((l) => !/^\|\s*[-:|\s]+\|/.test(l))
        .map((l) => l.replace(/^\||\|$/g, "").trim())
        .join("\n") });
      continue;
    }
    out.push({ kind: "p", text: line.trim() });
    i++;
  }
  return out;
}

function inline(text: string): React.ReactNode {
  const parts: React.ReactNode[] = [];
  let i = 0;
  let last = 0;
  const re = /\*\*([^*]+)\*\*/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    parts.push(<strong key={i++} className="text-ink-100 font-bold">{m[1]}</strong>);
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}

function renderMarkdown(md: string): React.ReactNode {
  const blocks = parseMarkdown(md);
  return (
    <>
      {blocks.map((b, idx) => {
        if (b.kind === "h1") {
          return <h1 key={idx} className="text-xl font-heading font-black text-ink-100 border-b border-ink-700/60 pb-2">{inline(b.text)}</h1>;
        }
        if (b.kind === "h2") {
          return <h2 key={idx} className="text-base font-heading font-bold text-ink-100 mt-4 border-b border-ink-700/40 pb-1.5">{inline(b.text)}</h2>;
        }
        if (b.kind === "h3") {
          return <h3 key={idx} className="text-sm font-heading font-bold text-ink-200 mt-3">{inline(b.text)}</h3>;
        }
        if (b.kind === "ul") {
          return (
            <ul key={idx} className="list-disc pl-5 space-y-1 text-ink-300">
              {b.items.map((it, k) => <li key={k}>{inline(it)}</li>)}
            </ul>
          );
        }
        if (b.kind === "ol") {
          return (
            <ol key={idx} className="list-decimal pl-5 space-y-1 text-ink-300">
              {b.items.map((it, k) => <li key={k}>{inline(it)}</li>)}
            </ol>
          );
        }
        if (b.kind === "quote") {
          return (
            <blockquote key={idx} className="rounded-r-md border-l-2 border-accent-home/45 bg-accent-home/5 pl-3 py-1.5 text-ink-200 text-[12px] leading-relaxed">
              {inline(b.text)}
            </blockquote>
          );
        }
        if (b.kind === "hr") return <hr key={idx} className="border-ink-700/50 my-2" />;
        if (b.kind === "p") {
          if (b.text.includes("|") || b.text.includes("\n")) {
            return (
              <pre key={idx} className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2 text-[11.5px] font-mono text-ink-200 overflow-x-auto whitespace-pre">
                {b.text}
              </pre>
            );
          }
          return <p key={idx} className="text-ink-300 leading-relaxed">{inline(b.text)}</p>;
        }
        return null;
      })}
    </>
  );
}
