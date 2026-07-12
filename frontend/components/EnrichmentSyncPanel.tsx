"use client";

/**
 * 同步面板：触发一次 /api/enrichment/sync 并展示结果。
 */
import { useState } from "react";
import { Loader2, PlayCircle, RefreshCw } from "lucide-react";
import { ApiError, syncEnrichment } from "@/lib/api";
import type { EnrichmentSyncResponse, DataProvidersResponse } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

const SYNC_TYPES: { value: string; cn: string; en: string }[] = [
  { value: "fixtures", cn: "赛程", en: "fixtures" },
  { value: "injuries", cn: "伤停", en: "injuries" },
  { value: "lineups", cn: "阵容", en: "lineups" },
  { value: "odds", cn: "实时赔率", en: "odds" },
  { value: "xg", cn: "xG 数据", en: "xG" },
];

export function EnrichmentSyncPanel({
  providers,
  onSynced,
}: {
  providers: DataProvidersResponse;
  onSynced?: () => void;
}) {
  const { t, locale } = useLanguage();
  const enabled = providers.providers.filter((p) => p.is_paid ? p.enabled : p.configured);
  const defaultProvider = enabled[0]?.provider ?? "api_football";
  const [provider, setProvider] = useState<string>(defaultProvider);
  const [competition, setCompetition] = useState<string>("Premier League");
  const [season, setSeason] = useState<string>("2026-2027");
  const [date, setDate] = useState<string>("");
  const [syncTypes, setSyncTypes] = useState<string[]>(["fixtures", "injuries", "odds"]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EnrichmentSyncResponse | null>(null);

  const toggleType = (tt: string) => {
    setSyncTypes((cur) => (cur.includes(tt) ? cur.filter((x) => x !== tt) : [...cur, tt]));
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    setResult(null);
    try {
      const r = await syncEnrichment({
        provider,
        competition,
        season,
        date: date || null,
        sync_types: syncTypes,
      });
      setResult(r);
      onSynced?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("enrichment.syncFailed"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-ink-100">{t("enrichment.syncTitle")}</h2>
        <p className="text-[11px] text-ink-500">{t("enrichment.syncHint")}</p>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <Field label={t("enrichment.provider")}>
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="select"
          >
            {providers.providers.map((p) => (
              <option key={p.provider} value={p.provider}>
                {p.provider} {!p.configured ? `（${t("enrichment.notConfigured")}）` : !p.enabled ? `（${t("enrichment.disabled")}）` : ""}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("enrichment.competition")}>
          <input value={competition} onChange={(e) => setCompetition(e.target.value)} className="input" />
        </Field>
        <Field label={t("enrichment.season")}>
          <input value={season} onChange={(e) => setSeason(e.target.value)} className="input" placeholder="2026-2027" />
        </Field>
        <Field label={t("enrichment.date")}>
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="input" />
        </Field>
      </div>
      <div>
        <p className="label text-ink-300 mb-1.5">{t("enrichment.syncTypes")}</p>
        <div className="flex flex-wrap gap-2">
          {SYNC_TYPES.map((st) => {
            const active = syncTypes.includes(st.value);
            const label = locale === "zh" ? st.cn : `${st.cn} ${st.en}`;
            return (
              <button
                key={st.value}
                type="button"
                onClick={() => toggleType(st.value)}
                className={[
                  "rounded-md border px-2.5 py-1 text-[11.5px] font-semibold",
                  active
                    ? "border-accent-home/40 bg-accent-home/10 text-accent-homeGlow"
                    : "border-ink-700/55 bg-ink-900/40 text-ink-400 hover:text-ink-200",
                ].join(" ")}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={handleSubmit}
          disabled={submitting || syncTypes.length === 0}
          className="btn-primary inline-flex items-center gap-2"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <PlayCircle className="h-4 w-4" />}
          <span>{submitting ? t("enrichment.syncing") : t("enrichment.syncNow")}</span>
        </button>
        <button
          type="button"
          onClick={() => {
            setResult(null);
            setError(null);
          }}
          className="btn-secondary inline-flex items-center gap-1.5"
        >
          <RefreshCw className="h-3.5 w-3.5" /> {t("common.cancel")}
        </button>
      </div>
      {error ? (
        <div className="rounded-md border border-rose-500/30 bg-rose-500/5 px-3 py-2 text-[11.5px] text-rose-300">
          {error}
        </div>
      ) : null}
      {result ? (
        <div className="rounded-md border border-emerald-500/25 bg-emerald-500/5 px-3 py-2 text-[11.5px] text-emerald-200/85 space-y-1">
          <p>
            <span className="font-semibold">{t("enrichment.provider")}</span>: {result.provider} ·{" "}
            <span className="font-semibold">{t("enrichment.synced")}</span>: {JSON.stringify(result.synced)} ·{" "}
            <span className="font-semibold">{t("enrichment.cached")}</span>: {result.cached ? t("common.yes") : t("common.no")}
          </p>
          {result.failed && result.failed.length > 0 ? (
            <p>
              <span className="font-semibold text-rose-300">{t("enrichment.failed")}</span>: {result.failed.join(", ")}
            </p>
          ) : null}
          {result.note ? <p className="text-ink-300">{result.note}</p> : null}
        </div>
      ) : null}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <p className="label text-ink-300">{label}</p>
      {children}
    </div>
  );
}
