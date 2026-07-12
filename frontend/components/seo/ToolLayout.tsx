import * as React from "react";
import { SEOPageShell } from "./SEOPageShell";
import { Breadcrumbs } from "./Breadcrumbs";
import { SEOHero } from "./SEOHero";
import { DisclaimerBlock } from "./DisclaimerBlock";
import { SignupCTA } from "./SignupCTA";

export interface ToolLayoutProps {
  title: string;
  description: string;
  calculator: React.ReactNode;
  howItWorks: React.ReactNode;
  faq?: React.ReactNode;
  related?: React.ReactNode;
  crumbs?: { label: string; href?: string }[];
}

export function ToolLayout(props: ToolLayoutProps & { locale?: "zh" | "en" }) {
  const locale = props.locale || "en";
  return (
    <SEOPageShell
      breadcrumbs={<Breadcrumbs items={props.crumbs || [
        { label: locale === "zh" ? "首页" : "Home", href: "/" },
        { label: locale === "zh" ? "工具" : "Tools", href: "/tools" },
        { label: props.title },
      ]} />}
      hero={
        <SEOHero
          eyebrow={locale === "zh" ? "免费工具" : "Free tool"}
          title={props.title}
          description={props.description}
        />
      }
      sidebar={
        <>
          <SignupCTA />
          <DisclaimerBlock
            text={locale === "zh"
              ? "本工具仅用于足球数据研究和教育分析。它不构成投注建议。在给定输入的前提下，计算的数学逻辑是精确的，但输入的合理性由用户自行负责。"
              : "This tool is provided for football data research and educational analysis. It is not betting advice. The math is exact given your inputs, but your inputs are still your responsibility."}
          />
        </>
      }
    >
      <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
        {props.calculator}
      </section>
      <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
        <h2 className="mb-2 text-base font-semibold text-ink-100">
          {locale === "zh" ? "工作原理" : "How it works"}
        </h2>
        <div className="space-y-2 text-sm leading-relaxed text-ink-300">
          {props.howItWorks}
        </div>
      </section>
      {props.faq}
      {props.related}
    </SEOPageShell>
  );
}
