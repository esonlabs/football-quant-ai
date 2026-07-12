"use client";

import { useState } from "react";
import { ApiError, updateAdminUser } from "@/lib/api";
import type { AdminUser } from "@/lib/types";

export function AdminUserTable({ users, onChanged }: { users: AdminUser[]; onChanged: () => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const patch = async (uid: string, payload: Partial<AdminUser>) => {
    setBusy(uid);
    try {
      await updateAdminUser(uid, payload);
      onChanged();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "更新失败");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="overflow-x-auto rounded-lg border border-ink-700/40">
      <table className="w-full text-xs text-ink-300">
        <thead>
          <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
            <th className="px-2 py-1.5 text-left">用户</th>
            <th className="px-2 py-1.5 text-left">邮箱</th>
            <th className="px-2 py-1.5 text-left">套餐</th>
            <th className="px-2 py-1.5 text-left">角色</th>
            <th className="px-2 py-1.5 text-left">状态</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.user_id} className="border-t border-ink-800/60">
              <td className="px-2 py-1.5 text-ink-100">{u.name || "—"}</td>
              <td className="px-2 py-1.5 font-mono">{u.email}</td>
              <td className="px-2 py-1.5 font-mono">{u.plan_code}</td>
              <td className="px-2 py-1.5">
                <select
                  defaultValue={u.role}
                  disabled={busy === u.user_id}
                  onChange={(e) => patch(u.user_id, { role: e.target.value as any })}
                  className="rounded-md border border-ink-700/50 bg-ink-900/60 px-1.5 py-0.5 text-[11px] text-ink-100"
                >
                  <option value="free">free</option>
                  <option value="pro">pro</option>
                  <option value="admin">admin</option>
                </select>
              </td>
              <td className="px-2 py-1.5">
                <select
                  defaultValue={u.status}
                  disabled={busy === u.user_id}
                  onChange={(e) => patch(u.user_id, { status: e.target.value })}
                  className="rounded-md border border-ink-700/50 bg-ink-900/60 px-1.5 py-0.5 text-[11px] text-ink-100"
                >
                  <option value="active">active</option>
                  <option value="disabled">disabled</option>
                  <option value="deleted">deleted</option>
                </select>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {error ? <p className="mt-2 text-[11px] text-rose-300">{error}</p> : null}
    </div>
  );
}
