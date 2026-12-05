import { Alert, Badge, Button, Card, Code, Group, Stack, Text, Textarea, Title } from "@mantine/core";
import { useEffect, useRef, useState } from "react";

import { ApiError, postJson, type AskResult, type Health, type Transcripts } from "../api";
import { day, stamp } from "../format";
import { useApi } from "../useApi";
import { AnswerView } from "./AnswerView";

const EXAMPLES = [
  "Why did fill rate drop in the West last week?",
  "Which five outlets had the lowest case fill rate last month?",
  "What was OTIF by region for the last complete quarter?",
  "Which routes are more than two hours late on more than one delivery in ten?",
  "Which categories drive the largest value of returns, and what is the leading reason code?",
];

/** Server text with `backticks` rendered as code, like the blue box's commands. */
function WithCode({ text }: { text: string }) {
  return (
    <>
      {text.split("`").map((part, i) => (i % 2 === 1 ? <Code key={i}>{part}</Code> : part))}
    </>
  );
}

function NoKey({ refresh }: { refresh?: string }) {
  const t = useApi<Transcripts>("/ask/transcripts", {}, refresh);
  return (
    <Stack>
      <Alert color="blue" variant="light" title="Ask-anything needs an Anthropic API key">
        Add <Code>ANTHROPIC_API_KEY=…</Code> to <Code>.env</Code> in the repository root and restart
        (<Code>docker compose up -d</Code>, or <Code>make dev</Code>). The rest of the app works
        without it. With a key, <Code>make evals</Code> records answers to the sample questions,
        which are then shown here.
      </Alert>
      {t.error && <Alert color="red">{t.error.message}</Alert>}
      {t.data && !t.data.recorded && (
        <Alert color="gray" variant="light" title="No transcripts yet">
          <WithCode text={t.data.message ?? ""} />
        </Alert>
      )}
      <Text size="sm">
        What each tool returns for the sample questions, with no language model involved:{" "}
        <Code>docs/evals/tool-dry-run.md</Code>
      </Text>
      {t.data?.transcripts.map((tr) => (
        <Card key={tr.case} withBorder>
          <Stack gap="xs">
            <Group justify="space-between">
              <Text fw={600}>{tr.question}</Text>
              <Badge color={tr.passed ? "teal" : "red"} variant="light">
                eval {tr.passed ? "passed" : "failed"}
              </Badge>
            </Group>
            <Text size="xs" c="dimmed">
              Recorded {stamp(tr.recorded_at)} · answered by {tr.served_by?.join(", ") || tr.model}{" "}
              ({tr.prompt_version}) · view {tr.view}{" "}
              · data as of {day(tr.data_as_of)}
            </Text>
            <AnswerView result={tr} />
          </Stack>
        </Card>
      ))}
    </Stack>
  );
}

export function AskScreen({ region, health }: { region: string | null; health?: Health }) {
  // ?q=... opens the screen with a question asked, so a question can be shared as a link
  const linked = useRef(new URLSearchParams(window.location.search).get("q"));
  const [question, setQuestion] = useState(linked.current ?? "");
  const [result, setResult] = useState<AskResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const view = region ?? "All regions";

  const submit = async (q: string) => {
    if (!q.trim()) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await postJson<AskResult>("/ask", { region }, { question: q }));
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    } finally {
      setBusy(false);
    }
  };

  const configured = health?.ask?.llm_configured;
  useEffect(() => {
    if (configured && linked.current) {
      const q = linked.current;
      linked.current = null; // ask once
      submit(q);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [configured]);

  return (
    <Stack gap="md">
      <Group justify="space-between" align="flex-end">
        <Title order={3}>Ask a question</Title>
        <Text size="sm" c="dimmed">
          View: <b>{view}</b> (set by the server; questions about other regions are refused)
        </Text>
      </Group>
      {!health ? null : !health.ask?.llm_configured ? (
        <NoKey refresh={health.data_built_at} />
      ) : (
        <>
          <Textarea
            placeholder="e.g. Why did fill rate drop in the West last week?"
            autosize
            minRows={2}
            value={question}
            onChange={(e) => setQuestion(e.currentTarget.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(question);
            }}
          />
          <Group gap="xs">
            <Button onClick={() => submit(question)} loading={busy}>
              Ask
            </Button>
            {EXAMPLES.map((q) => (
              <Button
                key={q}
                size="compact-xs"
                variant="subtle"
                onClick={() => {
                  setQuestion(q);
                  submit(q);
                }}
              >
                {q}
              </Button>
            ))}
          </Group>
          {error && (
            <Alert color={error.status === 403 ? "orange" : "red"} variant="light">
              {error.message}
            </Alert>
          )}
          {result && (
            <Card withBorder>
              <Text size="xs" c="dimmed" mb="xs">
                {result.question} · view {result.scope.label} · answered by{" "}
                {result.served_by?.join(", ") || result.model} · data as of{" "}
                {day(result.as_of)}
              </Text>
              <AnswerView result={result} />
            </Card>
          )}
        </>
      )}
    </Stack>
  );
}
