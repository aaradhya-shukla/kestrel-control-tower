import { Alert, Card, Group, Loader, Stack, Text, Tooltip } from "@mantine/core";
import type { ReactNode } from "react";

import type { ApiError } from "../api";

type Props = {
  title: string;
  /** The governed definition, shown on hover (from the registry via the API). */
  definition?: string;
  /** "Data as of ... · store built ..." */
  freshness?: string;
  error?: ApiError;
  loading?: boolean;
  badge?: ReactNode;
  children?: ReactNode;
};

/** A front-page tile. Errors (including 403 out of scope) show their message, never an empty
 *  chart or a blank number. */
export function Tile({ title, definition, freshness, error, loading, badge, children }: Props) {
  return (
    <Card withBorder padding="md" radius="md" h="100%">
      <Stack gap="xs" h="100%">
        <Group justify="space-between" wrap="nowrap" align="flex-start">
          <Tooltip label={definition ?? "No definition"} multiline w={340} withArrow>
            <Text fw={600} style={{ cursor: "help", textDecoration: "underline dotted" }}>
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
        {freshness && !error && (
          <Text size="xs" c="dimmed">
            {freshness}
          </Text>
        )}
      </Stack>
    </Card>
  );
}
