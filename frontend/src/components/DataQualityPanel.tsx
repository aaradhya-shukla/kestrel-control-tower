import { Badge, Stack, Table, Text, Title } from "@mantine/core";

import type { DataQuality, Finding } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

/** The findings of one group: what we found (with its count) and what we did about it. */
function Section({ label, findings }: { label: string; findings: Finding[] }) {
  return (
    <Stack gap={4}>
      <Title order={5}>{label}</Title>
      <Table verticalSpacing={4} fz="sm" layout="fixed">
        <Table.Thead>
          <Table.Tr>
            <Table.Th w={120}>ID</Table.Th>
            <Table.Th>Finding</Table.Th>
            <Table.Th w="38%">What we did</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {findings.map((f) => (
            <Table.Tr key={f.id}>
              <Table.Td>
                <Badge variant="light" color="gray" style={{ overflow: "visible" }} miw="fit-content">
                  {f.id}
                </Badge>
              </Table.Td>
              <Table.Td>
                <b>{f.title}.</b> {f.summary}
              </Table.Td>
              <Table.Td>{f.handling}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}

/** Data-quality findings for the whole data set, as a briefing grouped by impact. National on
 *  purpose: it ignores the view. */
export function DataQualityPanel({ refresh }: { refresh?: string }) {
  const r = useApi<DataQuality>("/data-quality", {}, refresh);
  const d = r.data;
  // the API returns findings in panel order; keep the groups in that order
  const groups: { label: string; findings: Finding[] }[] = [];
  for (const f of d?.findings ?? []) {
    const last = groups[groups.length - 1];
    if (last && last.label === f.group_label) last.findings.push(f);
    else groups.push({ label: f.group_label, findings: [f] });
  }
  return (
    <Tile
      title="Data quality"
      definition="Known problems in the source data, counted from the data on every request, grouped by impact, each with what the metrics do about it."
      freshness={d && freshness(d.as_of, d.data_built_at)}
      error={r.error}
      loading={r.loading}
      badge={<Badge color="blue">National · all regions</Badge>}
    >
      {d && (
        <Stack gap="md">
          <Text size="sm" c="dimmed">
            Covers the whole data set; the view selector does not change it.
          </Text>
          {groups.map((g) => (
            <Section key={g.label} label={g.label} findings={g.findings} />
          ))}
        </Stack>
      )}
    </Tile>
  );
}
