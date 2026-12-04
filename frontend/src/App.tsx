import { Container, Group, SegmentedControl, SimpleGrid, Stack, Text } from "@mantine/core";
import { useEffect, useState } from "react";

import type { Health, MetricResult } from "./api";
import { Header } from "./components/Header";
import {
  ExcursionsTile,
  FillTile,
  OnTimeTile,
  OtifTile,
  QuarterTile,
} from "./components/MetricTiles";
import { useApi } from "./useApi";

const PERIODS = [
  { value: "last_week", label: "Last week" },
  { value: "last_month", label: "Last month" },
  { value: "last_quarter", label: "Last quarter" },
  { value: "all_time", label: "All time" },
];

export function App() {
  const [region, setRegion] = useState<string | null>(null);
  const [period, setPeriod] = useState("last_month");
  const [tick, setTick] = useState(0);

  // /health every minute: a rebuild changes data_built_at, which refetches every tile.
  useEffect(() => {
    const id = setInterval(() => setTick((t) => t + 1), 60_000);
    return () => clearInterval(id);
  }, []);
  const health = useApi<Health>("/health", {}, tick);
  const refresh = health.data?.data_built_at;

  const regionList = useApi<MetricResult>(
    "/metrics/fill_rate_cases",
    { breakdown: "region" },
    refresh,
  );
  const regions = regionList.data?.rows.map((r) => r.label) ?? [];
  const view = { region, period, refresh };

  return (
    <Container size="xl" py="md">
      <Stack gap="lg">
        <Header
          health={health.data}
          regions={regions}
          region={region}
          onRegion={setRegion}
        />
        <Group justify="space-between">
          <Text fw={600}>{region ?? "All regions"}</Text>
          <SegmentedControl data={PERIODS} value={period} onChange={setPeriod} size="xs" />
        </Group>
        <SimpleGrid cols={{ base: 1, sm: 2, lg: 5 }}>
          <QuarterTile region={region} refresh={refresh} />
          <FillTile {...view} />
          <OnTimeTile {...view} />
          <OtifTile {...view} />
          <ExcursionsTile {...view} />
        </SimpleGrid>
      </Stack>
    </Container>
  );
}
