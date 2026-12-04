import { Badge, Text } from "@mantine/core";

import type { Health } from "../api";
import { Tile } from "./Tile";

/** Freight cost per delivered case. Until the freight ingest lands (step 4), the tile says why
 *  freight is not loaded, straight from /health. */
export function FreightTile({ health }: { health?: Health }) {
  const f = health?.freight;
  return (
    <Tile
      title="Freight cost per case"
      definition="Freight cost per delivered case, base and all-in, per warehouse. Joins the registry with the freight ingest (step 4); until then this tile reports the ingest status."
      loading={!health}
      badge={f && !f.loaded ? <Badge color="gray">Not loaded</Badge> : undefined}
    >
      {f && (
        <Text size="sm" c={f.loaded ? undefined : "dimmed"}>
          {f.message}
        </Text>
      )}
    </Tile>
  );
}
