import { PredictV2Form } from "@/components/PredictV2Form";
import { en } from "@/lib/i18n/en";
import { zh } from "@/lib/i18n/zh";
import { cookies } from "next/headers";

/**
 * Phase 10 预测 V2 页:
 * - 不需要登录 / 免责声明
 * - 直接对接 /api/predict_v2 (后端基于持久化 model_state + cache)
 * - 公开的真实模型预测入口
 */
export const dynamic = "force-dynamic";

function getDict() {
  let locale: "en" | "zh" = "en";
  try {
    const v = cookies().get("fqa.locale")?.value;
    if (v === "zh") locale = "zh";
  } catch {
    // ignore
  }
  return locale === "zh" ? zh : en;
}

export default function PredictV2Page() {
  const dict = getDict();
  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <header>
        <h1 className="text-2xl font-bold">{dict.predictV2.title}</h1>
        <p className="text-sm text-slate-500 mt-1">{dict.predictV2.subtitle}</p>
      </header>
      <PredictV2Form />
      <footer className="text-xs text-slate-400 border-t pt-3">
        {dict.predict.disclaimer}
      </footer>
    </div>
  );
}
