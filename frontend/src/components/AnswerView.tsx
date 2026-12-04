import { Accordion, Alert, Badge, Code, Group, Stack, Text } from "@mantine/core";

import type { AskResult, AskStatus, ToolCallRecord } from "../api";

const STATUS: Record<AskStatus, { label: string; color: string }> = {
  answered: { label: "Answered", color: "teal" },
  refused: { label: "Refused: out of scope", color: "orange" },
  cannot_answer: { label: "Not answerable yet", color: "gray" },
  blocked: { label: "Blocked: ungrounded numbers", color: "red" },
  failed: { label: "Failed", color: "red" },
  declined: { label: "Declined by the model", color: "yellow" },
  incomplete: { label: "No answer", color: "gray" },
};

function ToolCalls({ calls }: { calls: ToolCallRecord[] }) {
  if (calls.length === 0) {
    return (
      <Text size="sm" c="dimmed">
        No tools were called.
      </Text>
    );
  }
  return (
    <Accordion variant="separated" chevronPosition="left">
      {calls.map((c, i) => (
        <Accordion.Item key={i} value={String(i)}>
          <Accordion.Control>
            <Group gap="xs">
              <Code>{c.name}</Code>
              <Text size="xs" c="dimmed">
                {JSON.stringify(c.args)}
              </Text>
              {c.error && (
                <Badge color="red" size="xs">
                  error
                </Badge>
              )}
            </Group>
          </Accordion.Control>
          <Accordion.Panel>
            {c.error ? (
              <Text size="sm" c="red">
                {c.error}
              </Text>
            ) : (
              <Code block style={{ maxHeight: 360, overflow: "auto" }}>
                {JSON.stringify(c.output, null, 2)}
              </Code>
            )}
          </Accordion.Panel>
        </Accordion.Item>
      ))}
    </Accordion>
  );
}

/** One ask-anything answer: status, the text, the numbers grounding checked, the tools called. */
export function AnswerView({ result }: { result: Pick<AskResult, "status" | "answer" | "tool_calls" | "grounding"> }) {
  const s = STATUS[result.status] ?? { label: result.status, color: "gray" };
  const g = result.grounding;
  return (
    <Stack gap="sm">
      <Badge color={s.color} variant="light">
        {s.label}
      </Badge>
      {result.status === "answered" ? (
        <Text style={{ whiteSpace: "pre-wrap" }}>{result.answer}</Text>
      ) : (
        <Alert color={s.color} variant="light">
          {result.answer}
        </Alert>
      )}
      {g && g.checked.length > 0 && (
        <Group gap={4}>
          <Text size="xs" c="dimmed">
            Numbers checked against the tool results:
          </Text>
          {g.checked.map((n, i) => (
            <Badge key={i} size="xs" variant="outline" color={g.unmatched.includes(n) ? "red" : "teal"}>
              {n}
            </Badge>
          ))}
        </Group>
      )}
      <Text size="sm" fw={600}>
        Tools called
      </Text>
      <ToolCalls calls={result.tool_calls ?? []} />
    </Stack>
  );
}
