"use client";
/**
 * 通用 SEO 页面外壳
 *
 * 提供统一的 hero / content / sidebar 布局,所有 SEO 页面套用此壳保证视觉一致。
 */
import * as React from "react";

export interface SEOPageShellProps {
  hero?: React.ReactNode;
  breadcrumbs?: React.ReactNode;
  children: React.ReactNode;
  sidebar?: React.ReactNode;
  related?: React.ReactNode;
  cta?: React.ReactNode;
  disclaimer?: React.ReactNode;
  topAd?: React.ReactNode;
  inArticleAd?: React.ReactNode;
  bottomAd?: React.ReactNode;
}

export function SEOPageShell(props: SEOPageShellProps) {
  return (
    <div className="min-h-screen bg-ink-950 text-ink-100">
      <div className="mx-auto w-full max-w-6xl px-4 py-8">
        {props.breadcrumbs}
        {props.hero}
        {props.topAd}
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_280px]">
          <main className="space-y-6">
            {props.children}
            {props.inArticleAd}
            {props.related}
            {props.cta}
            {props.disclaimer}
            {props.bottomAd}
          </main>
          <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
            {props.sidebar}
          </aside>
        </div>
      </div>
    </div>
  );
}
