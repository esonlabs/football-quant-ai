import { OddsWorkspace } from "@/components/OddsWorkspace";
import { OddsView } from "@/components/OddsView";
import { DisclaimerGuard } from "@/components/DisclaimerGuard";
import { Suspense } from "react";

export const dynamic = "force-dynamic";

export default function OddsPage() {
  return (
    <DisclaimerGuard>
      <OddsView>
        <Suspense fallback={<div className="text-sm text-ink-400">加载赔率分析模块中...</div>}>
          <OddsWorkspace />
        </Suspense>
      </OddsView>
    </DisclaimerGuard>
  );
}
