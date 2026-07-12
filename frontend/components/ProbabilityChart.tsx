"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface Datum {
  name: string;
  value: number; // 0..1
  color: string;
}

const COLOR_FOR: Record<"home" | "draw" | "away", string> = {
  home: "#4f46e5",
  draw: "#d97706",
  away: "#e11d48",
};

function pct(v: number): string {
  if (!Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(1)}%`;
}

export function ProbabilityChart({
  homeWin,
  draw,
  awayWin,
}: {
  homeWin: number;
  draw: number;
  awayWin: number;
}) {
  const data: Datum[] = [
    { name: "主胜", value: homeWin, color: COLOR_FOR.home },
    { name: "平局", value: draw, color: COLOR_FOR.draw },
    { name: "客胜", value: awayWin, color: COLOR_FOR.away },
  ];
  return (
    <div className="h-52 w-full font-sans text-xs">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
          <CartesianGrid stroke="#22314d" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" stroke="#768cb5" tickLine={false} axisLine={false} className="font-bold" />
          <YAxis
            stroke="#768cb5"
            tickFormatter={(v: number) => `${Math.round(v * 100)}%`}
            domain={[0, 1]}
            tickLine={false}
            axisLine={false}
            className="font-mono"
          />
          <Tooltip
            contentStyle={{
              background: "#0e1626",
              border: "1px solid #22314d",
              borderRadius: 12,
              color: "#b3c4e3",
              boxShadow: "0 10px 15px -3px rgba(0, 0, 0, 0.5)",
            }}
            cursor={{ fill: "rgba(255,255,255,0.02)", radius: 6 }}
            formatter={(v: number) => [pct(v), "概率"]}
          />
          <Bar dataKey="value" radius={[6, 6, 0, 0]} barSize={40}>
            {data.map((d) => (
              <Cell key={d.name} fill={d.color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
