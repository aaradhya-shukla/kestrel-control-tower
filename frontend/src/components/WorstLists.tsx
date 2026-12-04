import { SimpleGrid, Table, Text } from "@mantine/core";

import type { MetricResult, OutletAnalysis, Row } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

type View = { region: string | null; period: string; refresh?: string };

function Note({ text }: { text?: string }) {
  return text ? (
    <Text size="xs" c="dimmed" mt="xs">
      {text}
    </Text>
  ) : null;
}

const short = (r: Row) =>
  r.numerator === null || r.denominator === null ? "n/a" : (r.denominator - r.numerator).toFixed(0);

/** Warehouses or routes by case fill, worst first, each with its order count and cases short. */
function BreakdownList({ by, title, limit, view, note }: {
  by: "warehouse" | "route";
  title: string;
  limit: number;
  view: View;
  note?: string;
}) {
  const r = useApi<MetricResult>(
    "/metrics/fill_rate_cases",
    { region: view.region, period: view.period, breakdown: by },
    view.refresh,
  );
  const d = r.data;
  const rows = [...(d?.rows ?? [])]
    .filter((x) => x.value !== null)
    .sort((a, b) => a.value! - b.value!)
    .slice(0, limit);
  return (
    <Tile
      title={title}
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <>
          <Text size="sm" c="dimmed">
            {d.period.label} · worst {rows.length} of {d.rows.length}
          </Text>
          <Table verticalSpacing={4} fz="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{by === "warehouse" ? "Warehouse" : "Route"}</Table.Th>
                <Table.Th ta="right">Case fill</Table.Th>
                <Table.Th ta="right">Orders</Table.Th>
                <Table.Th ta="right">Cases short</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {rows.map((x) => (
                <Table.Tr key={String(x.key)}>
                  <Table.Td>{x.label}</Table.Td>
                  <Table.Td ta="right">{x.formatted}</Table.Td>
                  <Table.Td ta="right">{x.count.toLocaleString()}</Table.Td>
                  <Table.Td ta="right">{short(x)}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          <Note text={note} />
        </>
      )}
    </Tile>
  );
}

export function WorstLists(view: View) {
  const outlets = useApi<OutletAnalysis>(
    "/analyses/lowest_fill_outlets",
    { region: view.region, period: view.period, n: 10 },
    view.refresh,
  );
  const d = outlets.data;
  return (
    <SimpleGrid cols={{ base: 1, md: 3 }}>
      <BreakdownList by="warehouse" title="Warehouses by case fill" limit={8} view={view} note={d?.note} />
      <BreakdownList by="route" title="Routes by case fill" limit={10} view={view} note={d?.note} />
      <Tile
        title="Lowest case fill outlets"
        definition={d?.definition}
        freshness={d && freshness(d.as_of, d.data_built_at)}
        error={outlets.error}
        loading={outlets.loading}
      >
        {d && (
          <>
            <Text size="sm" c="dimmed">
              {d.period.label} · {d.eligible_outlets} outlets with 5+ orders (excluded:{" "}
              {d.excluded_outlets.closed_or_deleted} closed or deleted,{" "}
              {d.excluded_outlets.below_min_orders} with fewer orders)
            </Text>
            {d.rows.length === 0 ? (
              <Text size="sm" mt="xs">
                No outlet in this view has 5 or more orders in {d.period.label}.
              </Text>
            ) : (
              <Table verticalSpacing={4} fz="sm">
                <Table.Thead>
                  <Table.Tr>
                    <Table.Th>Outlet</Table.Th>
                    <Table.Th ta="right">Case fill</Table.Th>
                    <Table.Th ta="right">Orders</Table.Th>
                    <Table.Th ta="right">Cases short</Table.Th>
                  </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {d.rows.map((o) => (
                    <Table.Tr key={o.outlet_code}>
                      <Table.Td>
                        {o.outlet_code}{" "}
                        <Text span size="xs" c="dimmed">
                          {o.outlet_name}, {o.city}
                        </Text>
                      </Table.Td>
                      <Table.Td ta="right">{o.formatted}</Table.Td>
                      <Table.Td ta="right">{o.orders}</Table.Td>
                      <Table.Td ta="right">{o.cases_short.toFixed(0)}</Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            )}
            <Note text={d.note} />
          </>
        )}
      </Tile>
    </SimpleGrid>
  );
}
