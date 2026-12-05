import { Group, Select, Stack, Text, Title, Tooltip } from "@mantine/core";

import type { Health } from "../api";
import { day, stamp } from "../format";

type Props = {
  health?: Health;
  regions: string[];
  region: string | null;
  onRegion: (r: string | null) => void;
};

const ALL = "All regions";

/** The data date stays prominent; the rest of the store's details sit behind a tooltip. */
function DataDetails({ health }: { health: Health }) {
  const w = health.data_window!;
  const details = (
    <Stack gap={2}>
      <span>
        Data from {day(w.data_start)} ({w.source})
      </span>
      <span>
        Orders through {day(health.data_through?.orders)}, dispatches through{" "}
        {day(health.data_through?.dispatches)}, returns through {day(health.data_through?.returns)}
      </span>
      {health.data_built_at && (
        <span>
          Store built {stamp(health.data_built_at)} in {health.build_seconds} s ({health.store})
        </span>
      )}
    </Stack>
  );
  return (
    <Tooltip label={details} multiline w={360} withArrow>
      <Text span size="xs" c="dimmed" className="has-tooltip">
        Data details ⓘ
      </Text>
    </Tooltip>
  );
}

export function Header({ health, regions, region, onRegion }: Props) {
  const w = health?.data_window;
  return (
    <Group justify="space-between" align="flex-end" wrap="wrap" gap="md">
      <Stack gap={2}>
        <Title order={2}>Kestrel Control Tower</Title>
        {health?.status === "ok" && w ? (
          <Group gap="sm" align="baseline">
            <Text size="sm">
              Data as of <b>{day(w.as_of)}</b>
            </Text>
            <DataDetails health={health} />
          </Group>
        ) : (
          <Text size="sm" c="red">
            {health?.message ?? "Checking data…"}
          </Text>
        )}
      </Stack>
      <Select
        label="View"
        description="Region you're viewing. Requests for other regions are refused by the server."
        data={[ALL, ...regions]}
        value={region ?? ALL}
        onChange={(v) => onRegion(!v || v === ALL ? null : v)}
        allowDeselect={false}
        w={260}
      />
    </Group>
  );
}
