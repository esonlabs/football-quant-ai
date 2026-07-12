"use client";
/**
 * AdSense 广告位
 *
 * - 开关关闭 / 缺 client / 缺 slot: 渲染占位框 "Ad slot disabled"
 * - 开启时: 渲染 <ins class="adsbygoogle"> 并 push 到 adsbygoogle queue
 *
 * 注意: adsbygoogle 是全局变量,通过 window 访问,避免 SSR 报错。
 */
import * as React from "react";
import { getAdSlots, isAdEnabled, type AdSlotId } from "@/lib/seo/adslots";

declare global {
  interface Window {
    adsbygoogle?: unknown[];
  }
}

export function AdSlot({ id }: { id: AdSlotId }) {
  const cfg = getAdSlots()[id];
  const enabled = isAdEnabled(id);
  const ref = React.useRef<HTMLModElement | null>(null);

  React.useEffect(() => {
    if (!enabled) return;
    if (typeof window === "undefined") return;
    try {
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    } catch {
      /* noop */
    }
  }, [enabled]);

  if (!enabled) {
    return (
      <div
        className={`flex items-center justify-center rounded-md border border-dashed border-ink-700 bg-ink-900/50 text-xs text-ink-500 ${cfg.className}`}
        aria-label="advertisement placeholder"
      >
        Ad slot disabled in development
      </div>
    );
  }
  return (
    <ins
      ref={ref}
      className={`adsbygoogle block ${cfg.className}`}
      data-ad-client={cfg.adClient}
      data-ad-slot={cfg.adSlot}
      data-ad-format="auto"
      data-full-width-responsive="true"
    />
  );
}
