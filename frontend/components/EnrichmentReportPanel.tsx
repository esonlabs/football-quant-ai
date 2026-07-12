"use client";

/**
 * 增强数据报告展示（轻量级 Markdown 渲染器）。
 */
import { Check, Copy, FileText } from "lucide-react";
import { useState } from "react";

interface EnrichmentReportPanelProps {
  markdown: string;
  disclaimer?: string;
}

export function EnrichmentReportPanel({ markdown, disclaimer }: EnrichmentReportPanelProps) {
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
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <div className="flex items-center justify-between border-b border-ink-700/50 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <p className="text-sm font-bold text-ink-100">增强数据报告 (Markdown)</p>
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
      <div className="max-h-[600px] overflow-y-auto px-5 py-4 text-[12.5px] leading-relaxed text-ink-200 font-medium whitespace-pre-wrap">
        {markdown}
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
