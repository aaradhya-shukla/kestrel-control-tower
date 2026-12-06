import { SimpleGrid, Stack, Table, Text } from "@mantine/core";

import type { Explanation } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

const TITLE = "What changed last week";

/** /explain for case fill, last week, in the view's scope (D-24). No LLM: every word and number
 *  below comes from the endpoint. */
export function WhatChanged({
  region,
  period,
  refresh,
}: {
  region: string | null;
  period: string;
  refresh?: string;
}) {
  const latest = period === "last_week";
  const r = useApi<Explanation>(
    latest ? "/explain" : null,
    { metric: "fill_rate_cases", period: "last_week", region },
    refresh,
  );
  if (!latest) {
    return (
      <Tile title={TITLE} definition="Case fill last week against the week before (D-24).">
        <Text size="sm" c="dimmed">
          Change explanation covers the latest week.
        </Text>
      </Tile>
    );
  }
  const d = r.data;
  return (
    <Tile
      title={TITLE}
      definition={d?.definition}
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
    >
      {d && (
        <Stack gap="xs">
          <Text size="sm">{d.headline}</Text>
          <Text size="sm" fw={600}>
            {d.verdict}
          </Text>
          {d.meaningful && (
            <SimpleGrid cols={{ base: 1, md: 3 }}>
              {d.decomposition.map((dim) => (
                <Stack gap={2} key={dim.dimension}>
                  <Text size="sm" fw={600}>
                    {dim.label}
                  </Text>
                  {dim.drivers.length === 0 ? (
                    <Text size="sm" c="dimmed">
                      —
                    </Text>
                  ) : (
                    <Table fz="sm" verticalSpacing={2} withRowBorders={false}>
                      <Table.Tbody>
                        {dim.drivers.map((e, i) => (
                          <Table.Tr key={e.label}>
                            <Table.Td w={20}>{i + 1}.</Table.Td>
                            <Table.Td>{e.label}</Table.Td>
                            <Table.Td ta="right" fw={600} style={{ whiteSpace: "nowrap" }}>
                              {e.formatted}
                            </Table.Td>
                            <Table.Td ta="right" c="dimmed">
                              {e.value_before} → {e.value_now} · {e.count_before} → {e.count_now}{" "}
                              orders
                            </Table.Td>
                          </Table.Tr>
                        ))}
                      </Table.Tbody>
                    </Table>
                  )}
                </Stack>
              ))}
            </SimpleGrid>
          )}
        </Stack>
      )}
    </Tile>
  );
}
