import * as React from "react";

/**
 * Sponsor Banner 占位
 *
 * 用于合作伙伴横幅位 / 联盟推广,后端 / env 暂未配置,目前只渲染带说明的占位框。
 */
export function SponsorBanner({
  label = "Sponsor banner",
  height = 80,
}: {
  label?: string;
  height?: number;
}) {
  return (
    <div
      className="flex w-full items-center justify-center rounded-md border border-dashed border-ink-700 bg-ink-900/60 text-xs uppercase tracking-widest text-ink-500"
      style={{ minHeight: height }}
      aria-label="sponsor banner placeholder"
    >
      {label} — slot reserved
    </div>
  );
}
