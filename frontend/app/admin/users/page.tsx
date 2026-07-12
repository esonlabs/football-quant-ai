"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, getAdminUsers, updateAdminUser } from "@/lib/api";
import { AdminGuard } from "@/components/AdminGuard";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { EmptyState } from "@/components/EmptyState";
import { Loader2 } from "lucide-react";
import type { AdminUser, UserRole } from "@/lib/types";

export default function AdminUsersPage() {
  return (
    <AdminGuard>
      <UsersBody />
    </AdminGuard>
  );
}

function UsersBody() {
  const [items, setItems] = useState<AdminUser[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState<string>("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await getAdminUsers({
        search: search || undefined,
        role: role || undefined,
        limit: 100,
      });
      setItems(r.items);
      setTotal(r.total);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "无法读取用户");
    } finally {
      setLoading(false);
    }
  }, [role, search]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const onPatch = async (uid: string, payload: Partial<AdminUser>) => {
    setBusyId(uid);
    try {
      await updateAdminUser(uid, payload);
      await refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "更新失败");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5 animate-fade-in-up">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-ink-100">用户管理</h1>
          <p className="text-sm text-ink-400">查看与调整用户角色、套餐与状态。</p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="搜索邮箱或姓名"
            className="rounded-md border border-ink-700/50 bg-ink-900/60 px-2 py-1.5 text-xs text-ink-200 outline-none focus:border-accent-home"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="rounded-md border border-ink-700/50 bg-ink-900/60 px-2 py-1.5 text-xs text-ink-200"
          >
            <option value="">全部角色</option>
            <option value="free">free</option>
            <option value="pro">pro</option>
            <option value="admin">admin</option>
          </select>
        </div>
      </header>

      {error ? (
        <div className="card border-rose-500/30 bg-rose-500/5 p-4 text-sm text-rose-300">{error}</div>
      ) : null}

      {loading ? (
        <div className="card border-ink-700/50 bg-ink-850/40 p-6 flex items-center gap-2 text-ink-300">
          <Loader2 className="h-4 w-4 animate-spin" /> 读取用户中...
        </div>
      ) : items.length === 0 ? (
        <EmptyState title="无用户" description="没有匹配的用户记录。" />
      ) : (
        <div className="card border-ink-700/50 bg-ink-850/40 p-3 overflow-x-auto">
          <table className="w-full text-xs text-ink-300">
            <thead>
              <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
                <th className="px-2 py-1.5 text-left">用户</th>
                <th className="px-2 py-1.5 text-left">邮箱</th>
                <th className="px-2 py-1.5 text-left">套餐</th>
                <th className="px-2 py-1.5 text-left">角色</th>
                <th className="px-2 py-1.5 text-left">状态</th>
                <th className="px-2 py-1.5 text-left">最近登录</th>
                <th className="px-2 py-1.5 text-right">操作</th>
              </tr>
            </thead>
            <tbody>
              {items.map((u) => (
                <tr key={u.user_id} className="border-t border-ink-800/60">
                  <td className="px-2 py-1.5 text-ink-100">{u.name || "—"}</td>
                  <td className="px-2 py-1.5 font-mono">{u.email}</td>
                  <td className="px-2 py-1.5 font-mono">{u.plan_code}</td>
                  <td className="px-2 py-1.5">
                    <select
                      defaultValue={u.role}
                      disabled={busyId === u.user_id}
                      onChange={(e) => onPatch(u.user_id, { role: e.target.value as UserRole })}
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
                      disabled={busyId === u.user_id}
                      onChange={(e) => onPatch(u.user_id, { status: e.target.value })}
                      className="rounded-md border border-ink-700/50 bg-ink-900/60 px-1.5 py-0.5 text-[11px] text-ink-100"
                    >
                      <option value="active">active</option>
                      <option value="disabled">disabled</option>
                      <option value="deleted">deleted</option>
                    </select>
                  </td>
                  <td className="px-2 py-1.5 text-ink-500">{u.last_login_at || "—"}</td>
                  <td className="px-2 py-1.5 text-right">
                    <button
                      type="button"
                      onClick={() => onPatch(u.user_id, { plan_code: u.role === "admin" ? "admin" : u.role === "pro" ? "pro_monthly" : "free" })}
                      className="btn-ghost text-[11px]"
                    >
                      同步套餐
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-[11px] text-ink-500">共 {total} 个用户</p>
        </div>
      )}
      <RiskDisclaimer />
    </div>
  );
}
