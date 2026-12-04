import { Text } from "@mantine/core";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { MetricResult } from "../api";
import { day, freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

/** Weekly case fill for the current view over the last 13 complete Monday–Sunday weeks. */
export function WeeklyChart({ region, refresh }: { region: string | null; refresh?: string }) {
  const r = useApi<MetricResult>(
    "/metrics/fill_rate_cases",
    { region, period: "weeks:13", breakdown: "week" },
    refresh,
  );
  const d = r.data;
  const points =
    d?.rows.map((row) => ({
      week: day(String(row.key)).replace(/ \d{4}$/, ""),
      fill: row.value === null ? null : row.value * 100,
      formatted: row.formatted,
      orders: row.count,
    })) ?? [];
  return (
    <Tile
      title={`Weekly case fill · ${region ?? "All regions"}`}
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <>
          <Text size="sm" c="dimmed" mb="xs">
            {d.period.label} · week starting Monday
          </Text>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={points} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="week" fontSize={12} />
              <YAxis
                domain={["auto", "auto"]}
                tickFormatter={(v: number) => `${v.toFixed(1)}%`}
                fontSize={12}
                width={44}
              />
              <Tooltip
                formatter={(_v, _n, item) => [
                  `${item.payload.formatted} (${item.payload.orders.toLocaleString()} orders)`,
                  "Case fill",
                ]}
                labelFormatter={(w) => `Week of ${w}`}
              />
              <Line
                type="monotone"
                dataKey="fill"
                stroke="#1c7ed6"
                strokeWidth={2}
                dot
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}
    </Tile>
  );
}
