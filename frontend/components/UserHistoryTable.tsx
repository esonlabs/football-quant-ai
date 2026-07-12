/**
 * 用户历史记录表（简化版，预留给后端使用）。
 */
"use client";

export function UserHistoryTable({ items, columns }: {
  items: Array<Record<string, any>>;
  columns: Array<{ key: string; label: string; render?: (v: any, row: any) => React.ReactNode }>;
}) {
  return (
    <div className="overflow-x-auto rounded-lg border border-ink-700/40">
      <table className="w-full text-xs text-ink-300">
        <thead>
          <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
            {columns.map((c) => (
              <th key={c.key} className="px-2 py-1.5 text-left">{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((row, i) => (
            <tr key={i} className="border-t border-ink-800/60">
              {columns.map((c) => (
                <td key={c.key} className="px-2 py-1.5">
                  {c.render ? c.render(row[c.key], row) : (row[c.key] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
