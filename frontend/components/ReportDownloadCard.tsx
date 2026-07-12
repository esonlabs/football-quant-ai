/**
 * 报告下载卡（用户中心历史页面里给单条历史记录嵌的下载按钮）。
 */
"use client";

import { useState } from "react";
import { Loader2, FileText } from "lucide-react";
import { ApiError, exportReport } from "@/lib/api";

export function ReportDownloadCard({
  reportType,
  sourceId,
  title,
}: {
  reportType: "prediction" | "odds_analysis" | "backtest";
  sourceId: string;
  title?: string;
}) {
  const [busy, setBusy] = useState<"pdf" | "markdown" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const dl = async (format: "pdf" | "markdown") => {
    setBusy(format);
    setError(null);
    try {
      const r = await exportReport({
        report_type: reportType,
        source_id: sourceId,
        format,
        title,
      });
      window.open(r.download_url, "_blank");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "导出失败");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="inline-flex items-center gap-2">
      <button type="button" onClick={() => dl("markdown")} disabled={!!busy} className="btn-ghost text-xs">
        {busy === "markdown" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />}
        MD
      </button>
      <button type="button" onClick={() => dl("pdf")} disabled={!!busy} className="btn-ghost text-xs">
        {busy === "pdf" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />}
        PDF
      </button>
      {error ? <span className="text-[10px] text-rose-300">{error}</span> : null}
    </div>
  );
}
