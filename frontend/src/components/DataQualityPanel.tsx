import { Badge, Table, Text, Tooltip } from "@mantine/core";

import type { DataQuality } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

/** Data-quality findings for the whole data set. National on purpose: it ignores the view. */
export function DataQualityPanel({ refresh }: { refresh?: string }) {
  const r = useApi<DataQuality>("/data-quality", {}, refresh);
  const d = r.data;
  return (
    <Tile
      title="Data quality"
      definition="Known problems in the source data, counted from the data on every request. Hover a finding for how the metrics handle it."
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
      badge={<Badge color="blue">National · all regions</Badge>}
    >
      {d && (
        <>
          <Text size="sm" c="dimmed">
            Covers the whole data set; the view selector does not change it.
          </Text>
          <Table verticalSpacing={4} fz="sm" mt="xs">
            <Table.Thead>
              <Table.Tr>
                <Table.Th w={110}>ID</Table.Th>
                <Table.Th>Finding</Table.Th>
                <Table.Th ta="right" w={150}>
                  Count
                </Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {d.findings.map((f, i) => (
                <Table.Tr key={`${f.id}-${i}`}>
                  <Table.Td>
                    <Badge
                      variant={f.major ? "filled" : "light"}
                      color={f.major ? "red" : "gray"}
                      style={{ overflow: "visible" }}
                      miw="fit-content"
                    >
                      {f.id}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    <Tooltip label={f.handling} multiline w={360} withArrow>
                      <Text size="sm" style={{ cursor: "help" }}>
                        <b>{f.title}.</b> {f.summary}
                      </Text>
                    </Tooltip>
                  </Table.Td>
                  <Table.Td ta="right">{f.count_text}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </>
      )}
    </Tile>
  );
}
