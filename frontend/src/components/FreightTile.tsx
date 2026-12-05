import { Badge, Table, Text } from "@mantine/core";

import type { Health } from "../api";
import { freshness } from "../format";
import { useApi } from "../useApi";
import { Tile } from "./Tile";

type FreightRow = {
  warehouse: string;
  warehouse_code: string;
  invoices: number;
  delivered_cases: number;
  base_per_case_formatted: string;
  all_in_per_case_formatted: string;
  disputed_invoices: number;
  disputed_all_in_formatted: string;
  disputed_share_formatted: string;
};

type Freight = {
  loaded: boolean;
  message?: string;
  definition: string;
  note?: string;
  period: { label: string };
  rows: FreightRow[];
  as_of: string;
  data_built_at: string | null;
};

/** Freight cost per delivered case by warehouse for the page period. National only: invoices are
 *  not tied to a region, so a region view says so instead of pretending to split them. */
export function FreightTile({
  health,
  period,
  region,
}: {
  health?: Health;
  period: string;
  region: string | null;
}) {
  const f = health?.freight;
  const r = useApi<Freight>(
    f?.loaded ? "/analyses/freight_per_case_by_warehouse" : null,
    { period },
    health?.data_built_at,
  );
  const d = r.data;
  return (
    <Tile
      title="Freight cost per case"
      definition={d?.definition ?? "Freight cost per delivered case by warehouse, base and all-in."}
      freshness={d ? freshness(d.as_of, d.data_built_at) : undefined}
      error={r.error}
      loading={!health || (f?.loaded && r.loading && !d)}
      badge={
        f?.loaded ? (
          <Badge color="blue" variant="light">
            National
          </Badge>
        ) : (
          <Badge color="gray">Not loaded</Badge>
        )
      }
    >
      {f && !f.loaded && (
        <Text size="sm" c="dimmed">
          {f.message}
        </Text>
      )}
      {d && !d.loaded && (
        <Text size="sm" c="dimmed">
          {d.message}
        </Text>
      )}
      {d?.loaded && (
        <>
          <Text size="sm" c="dimmed">
            {d.period.label} · {f?.message}
            {region ? ` · not split by region: invoices name a warehouse, not the outlet's region` : ""}
          </Text>
          <Table verticalSpacing={2} fz="sm" mt={4}>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Warehouse</Table.Th>
                <Table.Th ta="right">Base / case</Table.Th>
                <Table.Th ta="right">All-in / case</Table.Th>
                <Table.Th ta="right">Invoices</Table.Th>
                <Table.Th ta="right">Cases</Table.Th>
                <Table.Th ta="right">Of which disputed</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {d.rows.map((w) => (
                <Table.Tr key={w.warehouse_code}>
                  <Table.Td>{w.warehouse}</Table.Td>
                  <Table.Td ta="right">{w.base_per_case_formatted}</Table.Td>
                  <Table.Td ta="right">{w.all_in_per_case_formatted}</Table.Td>
                  <Table.Td ta="right">{w.invoices.toLocaleString()}</Table.Td>
                  <Table.Td ta="right">{Math.round(w.delivered_cases).toLocaleString()}</Table.Td>
                  <Table.Td ta="right">
                    {w.disputed_all_in_formatted} ({w.disputed_share_formatted}, {w.disputed_invoices}{" "}
                    invoices)
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          {d.note && (
            <Text size="xs" c="dimmed" mt={4}>
              {d.note}
            </Text>
          )}
        </>
      )}
    </Tile>
  );
}
