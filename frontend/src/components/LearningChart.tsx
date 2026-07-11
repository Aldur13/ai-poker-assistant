import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { LearningCurvePoint } from '../types';

interface LearningChartProps {
  data: LearningCurvePoint[];
}

// Both series share the same unit (chips) so a single y-axis is correct here — a second
// axis for a different unit (e.g. win rate) would be a dual-axis chart, which reads as two
// unrelated trends overlaid and is avoided throughout this app's charts.
export function LearningChart({ data }: LearningChartProps) {
  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-center text-sm text-neutral-500">
        No learning data yet — start a simulation with "Enable learning" checked to populate the curve.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
          <CartesianGrid stroke="rgba(255,255,255,0.08)" vertical={false} />
          <XAxis
            dataKey="hand_number"
            tick={{ fill: '#a3a3a3', fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: 'rgba(255,255,255,0.15)' }}
          />
          <YAxis tick={{ fill: '#a3a3a3', fontSize: 11 }} tickLine={false} axisLine={false} width={44} />
          <Tooltip
            contentStyle={{
              background: '#171717',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: 8,
              fontSize: 12,
            }}
            labelStyle={{ color: '#e5e5e5' }}
            labelFormatter={(v) => `Hand ${v}`}
            formatter={(value) => Number(value).toFixed(2)}
          />
          <Legend wrapperStyle={{ fontSize: 12, color: '#a3a3a3' }} />
          <Line
            type="monotone"
            dataKey="avg_return_cumulative"
            name="Cumulative avg return"
            stroke="#fbbf24"
            strokeWidth={2}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="avg_return_window"
            name="Recent window avg return"
            stroke="#38bdf8"
            strokeWidth={2}
            strokeOpacity={0.75}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
