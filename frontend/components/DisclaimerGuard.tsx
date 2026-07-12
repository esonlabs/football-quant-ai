"use client";

import { useEffect, useState } from "react";
import { DisclaimerModal } from "./DisclaimerModal";
import { useAuth } from "@/lib/auth-context";
import { isAuthenticated } from "@/lib/auth";

/**
 * 顶层免责声明包裹组件：登录且需要 ack 时弹出。
 * 适用于 /predict、/odds、/backtest 等需要 ack 的页面。
 */
export function DisclaimerGuard({ children }: { children: React.ReactNode }) {
  const { user, refresh } = useAuth();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (isAuthenticated(user) && user?.needs_disclaimer_ack) {
      setOpen(true);
    } else {
      setOpen(false);
    }
  }, [user]);

  return (
    <>
      {children}
      <DisclaimerModal
        open={open}
        version={user?.current_disclaimer_version || "v1.0"}
        onClose={async () => {
          setOpen(false);
          await refresh();
        }}
      />
    </>
  );
}
