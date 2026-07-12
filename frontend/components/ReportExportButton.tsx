/**
 * 报告导出按钮（PDF / Markdown）。
 */
"use client";

import { useState } from "react";
import { FileDown, Loader2 } from "lucide-react";
import { ApiError, exportReport } from "@/lib/api";

export function ReportExportButton({
  reportType,
  sourceId,
  title,
  format = "markdown",
  disabled,
}: {
  reportType: "prediction" | "odds_analysis" | "backtest";
  sourceId: string;
  title?: string;
  format?: "pdf" | "markdown";
  disabled?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onClick = async () => {
    setBusy(true);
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
      setBusy(false);
    }
  };

  return (
    <div className="inline-flex flex-col items-end gap-1">
      <button
        type="button"
        onClick={onClick}
        disabled={disabled || busy}
        className="btn-ghost text-xs"
      >
        {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileDown className="h-3.5 w-3.5" />}
        导出 {format.toUpperCase()}
      </button>
      {error ? <p className="text-[10px] text-rose-300">{error}</p> : null}
    </div>
  );
}
