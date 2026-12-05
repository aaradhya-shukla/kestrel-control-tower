import { Alert, Card, Group, Loader, Stack, Text, Tooltip } from "@mantine/core";
import { createContext, useContext, type ReactNode } from "react";

import type { ApiError } from "../api";
import { differs, freshnessText, type Stamp } from "../format";

/** The header's data date and store build. A tile repeats its own only when it differs. */
export const HeaderStamp = createContext<Stamp | null>(null);

type Props = {
  title: string;
  /** The governed definition, shown on hover (from the registry via the API). */
  definition?: string;
  /** Shown above the definition in the same tooltip (e.g. how a regional view is cut). */
  note?: string;
  /** The tile's data date and store build; shown only when it differs from the header's. */
  freshness?: Stamp;
  error?: ApiError;
  loading?: boolean;
  badge?: ReactNode;
  children?: ReactNode;
};

/** A front-page tile. Errors (including 403 out of scope) show their message, never an empty
 *  chart or a blank number. */
export function Tile({
  title,
  definition,
  note,
  freshness,
  error,
  loading,
  badge,
  children,
}: Props) {
  const header = useContext(HeaderStamp);
  const label = note ? (
    <>
      <b>{note}</b>
      <br />
      <br />
      {definition ?? "No definition"}
    </>
  ) : (
    (definition ?? "No definition")
  );
  return (
    <Card withBorder padding="md" radius="md" h="100%">
      <Stack gap="xs" h="100%">
        <Group justify="space-between" wrap="nowrap" align="flex-start">
          <Tooltip label={label} multiline w={340} withArrow>
            <Text fw={600} className="has-tooltip">
              {title}
            </Text>
          </Tooltip>
          {badge}
        </Group>
        {error ? (
          <Alert color={error.status === 403 ? "orange" : "red"} variant="light" p="xs">
            {error.message}
          </Alert>
        ) : loading ? (
          <Loader size="sm" />
        ) : (
          <div style={{ flex: 1 }}>{children}</div>
        )}
        {freshness && !error && differs(freshness, header) && (
          <Text size="xs" c="dimmed">
            {freshnessText(freshness)}
          </Text>
        )}
      </Stack>
    </Card>
  );
}
