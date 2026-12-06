import { Container, Group, SegmentedControl, SimpleGrid, Stack, Tabs, Text } from "@mantine/core";
import { useEffect, useState } from "react";

import type { Health, MetricResult } from "./api";
import { AskScreen } from "./components/AskScreen";
import { DataQualityPanel } from "./components/DataQualityPanel";
import { FreightTile } from "./components/FreightTile";
import { Header } from "./components/Header";
import { HeaderStamp } from "./components/Tile";
import {
  ExcursionsTile,
  FillTile,
  OnTimeTile,
  OtifTile,
  QuarterTile,
} from "./components/MetricTiles";
import { WeeklyChart } from "./components/WeeklyChart";
import { WhatChanged } from "./components/WhatChanged";
import { WorstLists } from "./components/WorstLists";
import { useApi } from "./useApi";

const PERIODS = [
  { value: "last_week", label: "Last week" },
  { value: "last_month", label: "Last month" },
  { value: "last_quarter", label: "Last quarter" },
  { value: "all_time", label: "All time" },
];

export function App() {
  // The view and period live in the URL (?region=West&period=last_week) so a page can be
  // shared and bookmarked.
  const query = () => new URLSearchParams(window.location.search);
  const setQuery = (key: string, value: string | null) => {
    const q = query();
    if (value) q.set(key, value);
    else q.delete(key);
    window.history.replaceState(null, "", q.toString() ? `?${q}` : window.location.pathname);
  };
  const [region, setRegionState] = useState<string | null>(() => query().get("region"));
  const setRegion = (r: string | null) => {
    setQuery("region", r);
    setRegionState(r);
  };
  const [period, setPeriodState] = useState(() => {
    const p = query().get("period");
    return PERIODS.some((x) => x.value === p) ? p! : "last_month";
  });
  const setPeriod = (p: string) => {
    setQuery("period", p === "last_month" ? null : p);
    setPeriodState(p);
  };
  const [screen, setScreenState] = useState(() =>
    query().get("screen") === "ask" ? "ask" : "front",
  );
  const setScreen = (v: string | null) => {
    const next = v === "ask" ? "ask" : "front";
    setQuery("screen", next === "ask" ? "ask" : null);
    setScreenState(next);
  };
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
  // Tiles repeat "Data as of … · store built …" only when theirs differs from this.
  const headerStamp = health.data?.data_window
    ? { asOf: health.data.data_window.as_of, builtAt: health.data.data_built_at }
    : null;

  return (
    <HeaderStamp.Provider value={headerStamp}>
    <Container size="xl" py="md">
      <Stack gap="lg">
        <Header
          health={health.data}
          regions={regions}
          region={region}
          onRegion={setRegion}
        />
        <Tabs value={screen} onChange={setScreen}>
          <Tabs.List>
            <Tabs.Tab value="front">Front page</Tabs.Tab>
            <Tabs.Tab value="ask">Ask</Tabs.Tab>
          </Tabs.List>
        </Tabs>
        {screen === "ask" ? (
          <AskScreen region={region} health={health.data} />
        ) : (
          <>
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
          <WhatChanged {...view} />
          <WeeklyChart region={region} refresh={refresh} />
          <WorstLists {...view} />
          <FreightTile health={health.data} period={period} region={region} />
          <DataQualityPanel refresh={refresh} />
          </>
        )}
      </Stack>
    </Container>
    </HeaderStamp.Provider>
  );
}
