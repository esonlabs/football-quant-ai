"use client";

import { Suspense } from "react";
import { LoginButton } from "@/components/LoginButton";

export default function LoginPage() {
  return (
    <div className="min-h-[calc(100vh-200px)] flex items-center justify-center">
      <div className="card max-w-md w-full p-6 sm:p-8 space-y-6 border-ink-700/50 bg-ink-850/60 shadow-glass">
        <header className="space-y-1 text-center">
          <h1 className="font-heading text-2xl font-bold text-ink-100">登录 Football Quant AI</h1>
          <p className="text-sm text-ink-400">使用 Google 账号快速登录，解锁预测、赔率价值、回测与高级报告。</p>
        </header>
        <Suspense fallback={<div className="text-ink-400 text-sm">加载登录组件...</div>}>
          <LoginButton />
        </Suspense>
      </div>
    </div>
  );
}
