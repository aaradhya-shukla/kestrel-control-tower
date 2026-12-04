import { Alert, Group, SimpleGrid, Table, Text } from "@mantine/core";

import type { Ranking } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

type View = { region: string | null; period: string; refresh?: string };

const COLUMN = { outlets: "Outlet", warehouses: "Warehouse", routes: "Route" } as const;

/** One worst-first list under the shared ranking rule: only entities with 5+ orders are ranked,
 *  with N of M qualifying, the view's average beside it, and a plain message when the period is
 *  too short to rank meaningfully. */
function RankingList({ name, n, view }: { name: string; n: number; view: View }) {
  const r = useApi<Ranking>(
    `/analyses/${name}`,
    { region: view.region, period: view.period, n },
    view.refresh,
  );
  const d = r.data;
  return (
    <Tile
      title={d?.label ?? "Ranking"}
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <>
          <Group justify="space-between" align="flex-start" wrap="nowrap" gap="xs">
            <Text size="sm" c="dimmed">
              {d.period.label} · {d.ranked_among}
              {d.excluded.closed_or_deleted
                ? ` (${d.excluded.closed_or_deleted} closed or deleted excluded)`
                : ""}
            </Text>
            <div style={{ textAlign: "right", flexShrink: 0 }}>
              <Text fw={700}>{d.view_average.formatted}</Text>
              <Text size="xs" c="dimmed">
                {d.view_average.label}
              </Text>
            </div>
          </Group>
          {d.message && (
            <Alert color={d.qualifying === 0 ? "gray" : "yellow"} variant="light" p="xs" my="xs">
              {d.message}
            </Alert>
          )}
          {d.rows.length > 0 && (
            <Table verticalSpacing={4} fz="sm">
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>{COLUMN[d.entity as keyof typeof COLUMN] ?? d.entity}</Table.Th>
                  <Table.Th ta="right">Case fill</Table.Th>
                  <Table.Th ta="right">Orders</Table.Th>
                  <Table.Th ta="right">Cases short</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {d.rows.map((x) => (
                  <Table.Tr key={String(x.key)}>
                    <Table.Td>
                      {x.outlet_code ? (
                        <>
                          {x.outlet_code}{" "}
                          <Text span size="xs" c="dimmed">
                            {x.outlet_name}, {x.city}
                          </Text>
                        </>
                      ) : (
                        x.label
                      )}
                    </Table.Td>
                    <Table.Td ta="right">{x.formatted}</Table.Td>
                    <Table.Td ta="right">{x.orders.toLocaleString()}</Table.Td>
                    <Table.Td ta="right">
                      {x.cases_short === null ? "n/a" : x.cases_short.toFixed(0)}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          )}
          <Text size="xs" c="dimmed" mt="xs">
            {d.note}
          </Text>
        </>
      )}
    </Tile>
  );
}

export function WorstLists(view: View) {
  return (
    <SimpleGrid cols={{ base: 1, md: 3 }}>
      <RankingList name="lowest_fill_warehouses" n={8} view={view} />
      <RankingList name="lowest_fill_routes" n={10} view={view} />
      <RankingList name="lowest_fill_outlets" n={10} view={view} />
    </SimpleGrid>
  );
}
