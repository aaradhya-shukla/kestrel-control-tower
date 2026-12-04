import { Group, Select, Stack, Text, Title } from "@mantine/core";

import type { Health } from "../api";
import { day, stamp } from "../format";

type Props = {
  health?: Health;
  regions: string[];
  region: string | null;
  onRegion: (r: string | null) => void;
};

const ALL = "All regions";

export function Header({ health, regions, region, onRegion }: Props) {
  const w = health?.data_window;
  return (
    <Group justify="space-between" align="flex-end" wrap="wrap" gap="md">
      <Stack gap={2}>
        <Title order={2}>Kestrel Control Tower</Title>
        {health?.status === "ok" && w ? (
          <Text size="sm" c="dimmed">
            Data as of <b>{day(w.as_of)}</b> (from {day(w.data_start)}, {w.source}) · orders
            through {day(health.data_through?.orders)}, dispatches{" "}
            {day(health.data_through?.dispatches)}, returns {day(health.data_through?.returns)}
          </Text>
        ) : (
          <Text size="sm" c="red">
            {health?.message ?? "Checking data…"}
          </Text>
        )}
        {health?.data_built_at && (
          <Text size="xs" c="dimmed">
            Live store built {stamp(health.data_built_at)} in {health.build_seconds} s (
            {health.store})
          </Text>
        )}
      </Stack>
      <Select
        label="View"
        description="Sent to the server as the region scope"
        data={[ALL, ...regions]}
        value={region ?? ALL}
        onChange={(v) => onRegion(!v || v === ALL ? null : v)}
        allowDeselect={false}
        w={220}
      />
    </Group>
  );
}
