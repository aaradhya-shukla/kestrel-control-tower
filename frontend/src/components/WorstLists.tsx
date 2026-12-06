import { Alert, Group, SimpleGrid, Stack, Table, Text } from "@mantine/core";
import { useEffect, useState } from "react";

import type { Ranking } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

type View = { region: string | null; period: string; refresh?: string };

const COLUMN = { outlets: "Outlet", warehouses: "Warehouse", routes: "Route" } as const;

// In a regional view the lists are cut by the outlet's region, but warehouses and routes come
// from the delivery, so other regions' warehouses can appear.
const REGIONAL_TITLE: Record<string, (region: string) => string> = {
  lowest_fill_warehouses: (r) => `Warehouses that shipped ${r} orders`,
  lowest_fill_routes: (r) => `Routes that carried ${r} orders`,
};
const REGIONAL_NOTE =
  "The view is by the outlet's region. Warehouses and routes come from the delivery, so other " +
  "regions' warehouses can appear (see open question 8).";

/** One worst-first list under the shared ranking rule: only entities with 5+ orders are ranked,
 *  with N of M qualifying and the view's average beside it. When fewer than min_qualifying
 *  entities qualify, only the message is shown: a one-row "lowest" list reads as broken. */
function RankingList({
  name,
  n,
  view,
  onNote,
}: {
  name: string;
  n: number;
  view: View;
  onNote: (note: string) => void;
}) {
  const r = useApi<Ranking>(
    `/analyses/${name}`,
    { region: view.region, period: view.period, n },
    view.refresh,
  );
  const d = r.data;
  const regional = view.region ? REGIONAL_TITLE[name] : undefined;
  const tooThin = d ? d.qualifying < d.min_qualifying : false;
  useEffect(() => {
    if (d?.note) onNote(d.note);
  }, [d?.note, onNote]);
  return (
    <Tile
      title={regional ? regional(view.region!) : (d?.label ?? "Ranking")}
      definition={d?.definition}
      note={regional ? REGIONAL_NOTE : undefined}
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
            {!tooThin && (
              <div style={{ textAlign: "right", flexShrink: 0 }}>
                <Text fw={700}>{d.view_average.formatted}</Text>
                <Text size="xs" c="dimmed">
                  {d.view_average.label}
                </Text>
              </div>
            )}
          </Group>
          {d.message && (
            <Alert color={d.qualifying === 0 ? "gray" : "yellow"} variant="light" p="xs" my="xs">
              {d.message}
            </Alert>
          )}
          {!tooThin && d.rows.length > 0 && (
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
                      {x.cases_short === null ? "n/a" : Math.round(x.cases_short).toLocaleString()}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          )}
        </>
      )}
    </Tile>
  );
}

/** The three worst-first lists, with the ranking rule's small-sample note shown once below
 *  them rather than in each tile (the rule, and so the note, is shared). */
export function WorstLists(view: View) {
  const [note, setNote] = useState<string | null>(null);
  return (
    <Stack gap={4}>
      <SimpleGrid cols={{ base: 1, md: 3 }}>
        <RankingList name="lowest_fill_warehouses" n={8} view={view} onNote={setNote} />
        <RankingList name="lowest_fill_routes" n={10} view={view} onNote={setNote} />
        <RankingList name="lowest_fill_outlets" n={10} view={view} onNote={setNote} />
      </SimpleGrid>
      {note && (
        <Text size="xs" c="dimmed">
          {note}
        </Text>
      )}
    </Stack>
  );
}
