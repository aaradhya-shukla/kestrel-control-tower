import { Badge, Group, Stack, Table, Text, Tooltip } from "@mantine/core";

import type { ReactNode } from "react";

import type { MetricResult, SensitivityResult } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

type View = { region: string | null; period: string; refresh?: string };

function Big({ children }: { children: ReactNode }) {
  return (
    <Text fz={32} fw={700} lh={1.1}>
      {children}
    </Text>
  );
}

function Sub({ children }: { children: ReactNode }) {
  return (
    <Text size="sm" c="dimmed">
      {children}
    </Text>
  );
}

function useMetric(name: string, view: View) {
  return useApi<MetricResult>(
    `/metrics/${name}`,
    { region: view.region, period: view.period },
    view.refresh,
  );
}

/** "Q1 FY27" -> "Q1 FY26" */
function yearEarlier(label: string): string | null {
  const m = /^Q([1-4]) FY(\d{2})$/.exec(label);
  return m ? `Q${m[1]} FY${String(Number(m[2]) - 1).padStart(2, "0")}` : null;
}

export function QuarterTile({ region, refresh }: Omit<View, "period">) {
  const now = useApi<MetricResult>(
    "/metrics/fill_rate_cases",
    { region, period: "last_quarter" },
    refresh,
  );
  const prior = now.data ? yearEarlier(now.data.period.label) : null;
  const then = useApi<MetricResult>(
    prior ? "/metrics/fill_rate_cases" : null,
    { region, period: prior },
    refresh,
  );
  const a = now.data?.total.value;
  const b = then.data?.total.value;
  const change = a != null && b != null ? (a - b) * 100 : null;
  const title = now.data && prior ? `${now.data.period.label} vs ${prior} case fill` : "Quarter vs a year earlier";
  return (
    <Tile
      title={title}
      definition={now.data?.definition}
      freshness={now.data && freshness(now.data.as_of, now.data.data_built_at)}
      error={now.error ?? then.error}
      loading={now.loading || then.loading}
    >
      {now.data && then.data && (
        <Stack gap={4}>
          <Big>{now.data.total.formatted}</Big>
          <Sub>
            {then.data.total.formatted} in {prior} ·{" "}
            {/* Neutral on purpose: colour only ever means "beyond normal variation", and this
                change is not tested against a noise floor. */}
            <Tooltip label="Quarter-on-quarter change. Not tested against a noise floor." withArrow>
              <Text span fw={600} c="dimmed" className="has-tooltip">
                {change! >= 0 ? "+" : "−"}
                {Math.abs(change!).toFixed(1)} pts
              </Text>
            </Tooltip>
          </Sub>
          <Sub>
            {now.data.total.count.toLocaleString()} vs {then.data.total.count.toLocaleString()}{" "}
            orders
          </Sub>
        </Stack>
      )}
    </Tile>
  );
}

export function FillTile(view: View) {
  const cases = useMetric("fill_rate_cases", view);
  const eaches = useMetric("fill_rate_eaches", view);
  const d = cases.data;
  return (
    <Tile
      title="Fill rate"
      definition={d && `Cases (headline): ${d.definition} Eaches: ${eaches.data?.definition ?? ""}`}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={cases.error ?? eaches.error}
      loading={cases.loading || eaches.loading}
    >
      {d && eaches.data && (
        <Stack gap={4}>
          <Group align="baseline" gap="lg">
            <div>
              <Big>{d.total.formatted}</Big>
              <Sub>cases</Sub>
            </div>
            <div>
              <Text fz={24} fw={600}>
                {eaches.data.total.formatted}
              </Text>
              <Sub>eaches</Sub>
            </div>
          </Group>
          <Sub>
            {d.period.label} · {d.total.count.toLocaleString()} orders
          </Sub>
        </Stack>
      )}
    </Tile>
  );
}

export function OnTimeTile(view: View) {
  const r = useMetric("on_time_rate", view);
  const d = r.data;
  return (
    <Tile
      title="On time"
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <Stack gap={4}>
          <Big>{d.total.formatted}</Big>
          <Sub>
            within {d.params.on_time_minutes} min · {d.total.count.toLocaleString()} deliveries
          </Sub>
          <Sub>{d.period.label}</Sub>
        </Stack>
      )}
    </Tile>
  );
}

export function OtifTile(view: View) {
  const r = useApi<SensitivityResult>(
    "/metrics/otif_rate/sensitivity",
    { region: view.region, period: view.period },
    view.refresh,
  );
  const d = r.data;
  return (
    <Tile
      title="OTIF"
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <Stack gap={4}>
          <Group align="baseline" gap="xs">
            <Big>{d.total.formatted}</Big>
            <Sub>at 95% in full</Sub>
          </Group>
          {d.total.value != null && d.total.value < 0.05 && (
            <Text size="sm" fw={500}>
              No order line is delivered in full (F-01). Read the tolerance table.
            </Text>
          )}
          {/* one compact row: tolerances across, OTIF at each beneath */}
          <Table withRowBorders={false} verticalSpacing={0} horizontalSpacing={4} fz="sm">
            <Table.Thead>
              <Table.Tr>
                {d.sensitivity.map((row) => (
                  <Table.Th key={row.tolerance} ta="center" fw={500} c="dimmed">
                    {Math.round(row.tolerance * 100)}%
                  </Table.Th>
                ))}
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              <Table.Tr>
                {d.sensitivity.map((row) => (
                  <Table.Td key={row.tolerance} ta="center">
                    {row.formatted}
                  </Table.Td>
                ))}
              </Table.Tr>
            </Table.Tbody>
          </Table>
          <Sub>
            {d.period.label} · {d.total.count.toLocaleString()} orders
          </Sub>
        </Stack>
      )}
    </Tile>
  );
}

export function ExcursionsTile(view: View) {
  const r = useMetric("excursions_per_100_chilled", view);
  const d = r.data;
  return (
    <Tile
      title="Excursions per 100 chilled deliveries"
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <Stack gap={4}>
          {/* below the title, so the title wraps less */}
          {d.indicative && (
            <Badge color="yellow" style={{ alignSelf: "flex-start" }}>
              Indicative
            </Badge>
          )}
          <Big>{d.total.formatted}</Big>
          {d.caveat && (
            // one visible line (it changes how to read the number); the full caveat on hover
            <Tooltip label={d.caveat.text} multiline w={320} withArrow>
              <Text size="xs" c="yellow.9" className="has-tooltip">
                Indicative: the flag disagrees with recorded temperatures (
                {d.caveat.findings.join(", ")})
              </Text>
            </Tooltip>
          )}
          <Sub>
            {d.total.count.toLocaleString()} chilled deliveries · {d.period.label}
          </Sub>
        </Stack>
      )}
    </Tile>
  );
}
