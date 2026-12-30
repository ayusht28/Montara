/** Loaded only when results exist, because the chart library is the largest part of the app. */
import { Bar, BarChart, CartesianGrid, Cell, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Measure } from "../lib/results";

export interface BarRow {
  label: string;
  highlight: boolean;
  value: Measure;
}

interface Point {
  label: string;
  highlight: boolean;
  mean: number;
  spread: [number, number] | null;
}

const text = { fill: "var(--c-soft)", fontSize: 13 };

/** Horizontal bars, one per model, named on the left and with the value on the right. */
export default function ModelBars({
  rows,
  axisLabel,
  format,
  max,
  spreadName,
}: {
  rows: BarRow[];
  axisLabel: string;
  format: (v: number) => string;
  max?: number;
  spreadName: string | null;
}) {
  const data: Point[] = rows.map(({ label, highlight, value: { mean, low, high, std } }) => ({
    label,
    highlight,
    mean,
    spread: low !== null && high !== null ? [mean - low, high - mean] : std !== null ? [std, std] : null,
  }));
  return (
    <ResponsiveContainer width="100%" height={rows.length * 42 + 56}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 0, bottom: 24, left: 0 }}>
        <CartesianGrid horizontal={false} stroke="var(--c-line)" />
        <XAxis
          type="number"
          domain={[0, max ?? "auto"]}
          ticks={max === 1 ? [0, 0.5, 1] : undefined}
          tickCount={4}
          tick={text}
          tickLine={false}
          axisLine={{ stroke: "var(--c-line)" }}
          label={{ value: axisLabel, position: "insideBottom", offset: -16, ...text }}
        />
        <YAxis yAxisId="name" type="category" dataKey="label" width={128} tick={text} tickLine={false} axisLine={false} />
        {/* The values sit in their own column, so an interval line never crosses a number. */}
        <YAxis
          yAxisId="value"
          orientation="right"
          type="category"
          dataKey="label"
          width={76}
          tickLine={false}
          axisLine={false}
          tick={{ fill: "var(--c-ink)", fontSize: 13, fontWeight: 600 }}
          tickFormatter={(_, index: number) => (data[index] ? format(data[index].mean) : "")}
        />
        <Tooltip
          cursor={{ fill: "var(--c-raised)" }}
          isAnimationActive={false}
          content={({ active, payload }) => {
            const point = payload?.[0]?.payload as Point | undefined;
            if (!active || !point) return null;
            return (
              <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
                <p className="font-semibold">{format(point.mean)}</p>
                <p className="text-soft">{point.label}</p>
                {point.spread && (
                  <p className="text-soft">
                    {spreadName}: {format(point.mean - point.spread[0])} to {format(point.mean + point.spread[1])}
                  </p>
                )}
              </div>
            );
          }}
        />
        <Bar yAxisId="name" dataKey="mean" barSize={18} radius={[0, 4, 4, 0]} isAnimationActive={false}>
          {data.map((point) => (
            <Cell key={point.label} fill={point.highlight ? "var(--c-accent)" : "var(--c-mark-2)"} />
          ))}
          <ErrorBar dataKey="spread" direction="x" width={5} isAnimationActive={false} strokeWidth={2} stroke="var(--c-ink)" />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
