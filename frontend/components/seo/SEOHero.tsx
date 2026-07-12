import * as React from "react";

export interface SEOHeroProps {
  eyebrow?: string;
  title: string;
  description?: string;
  meta?: React.ReactNode;
  actions?: React.ReactNode;
}

export function SEOHero(props: SEOHeroProps) {
  return (
    <header className="mt-4 rounded-2xl border border-ink-700 bg-gradient-to-br from-ink-900 via-ink-850 to-ink-900 p-6 md:p-8">
      {props.eyebrow && (
        <div className="mb-2 text-xs uppercase tracking-widest text-accent-homeGlow">
          {props.eyebrow}
        </div>
      )}
      <h1 className="font-heading text-2xl font-semibold leading-tight text-ink-100 md:text-4xl">
        {props.title}
      </h1>
      {props.description && (
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-300 md:text-base">
          {props.description}
        </p>
      )}
      {props.meta && <div className="mt-4 flex flex-wrap gap-2">{props.meta}</div>}
      {props.actions && (
        <div className="mt-5 flex flex-wrap gap-3">{props.actions}</div>
      )}
    </header>
  );
}
