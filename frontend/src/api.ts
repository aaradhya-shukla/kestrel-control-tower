// Typed client for the FastAPI routes. Shapes mirror the backend responses.

export type Row = {
  key: string | number | null;
  label: string;
  value: number | null;
  formatted: string;
  numerator: number | null;
  denominator: number | null;
  count: number;
};

export type Period = { label: string; start: string; end: string; range: string };
export type Scope = { region_id: number | null; label: string };

export type MetricResult = {
  metric: string;
  label: string;
  definition: string;
  unit: "percent" | "per_100";
  count_noun: string;
  indicative: boolean;
  caveat: { text: string; findings: string[] } | null;
  scope: Scope;
  period: Period;
  params: Record<string, number>;
  total: Row;
  rows: Row[];
  as_of: string;
  data_built_at: string | null;
};

export type SensitivityResult = Omit<MetricResult, "rows"> & {
  sensitivity: (Row & { tolerance: number })[];
};

export type RankingRow = {
  rank: number;
  key: string | number;
  label: string;
  orders: number;
  cases_short: number | null;
  value: number | null;
  formatted: string;
  outlet_code?: string;
  outlet_name?: string;
  city?: string;
};

/** lowest_fill_outlets / _warehouses / _routes: one shared ranking rule (D-07). */
export type Ranking = {
  label: string;
  entity: string;
  definition: string;
  note: string;
  scope: Scope;
  period: Period;
  params: { n: number; min_orders: number };
  rows: RankingRow[];
  qualifying: number;
  min_qualifying: number;
  considered: number;
  ranked_among: string;
  excluded: { closed_or_deleted?: number };
  message: string | null;
  view_average: { label: string; value: number | null; formatted: string; orders: number };
  as_of: string;
  data_built_at: string | null;
};

export type Finding = {
  id: string;
  title: string;
  /** Panel section: money | page | blocked | cleaning; group_label is its heading. */
  group: "money" | "page" | "blocked" | "cleaning";
  group_label: string;
  count: number;
  out_of: number;
  /** The finding, with its count. */
  summary: string;
  /** What we did about it, shown in the panel. */
  handling: string;
};

/** /explain (D-24): a period against the previous one, its noise floor and, beyond it, the
 *  drivers by order status, warehouse and route. */
export type Driver = {
  label: string;
  contribution_pts: number;
  formatted: string;
  count_now: number;
  count_before: number;
  value_now: string;
  value_before: string;
};

export type Explanation = {
  metric: string;
  label: string;
  definition: string;
  scope: Scope;
  period: Period;
  previous_period: Period;
  now: { value: number; formatted: string; count: number };
  before: { value: number; formatted: string; count: number };
  change: { value: number; formatted: string };
  noise_floor: { value: number; formatted: string; sd: number; weeks: number };
  headline: string;
  meaningful: boolean;
  verdict: string;
  decomposition: { dimension: string; label: string; drivers: Driver[] }[];
  summary: string[];
  as_of: string;
  data_built_at: string | null;
};

export type DataQuality = {
  scope: "national";
  findings: Finding[];
  as_of: string;
  data_built_at: string | null;
};

export type Health = {
  status: "ok" | "no_store";
  message?: string;
  store?: string;
  data_built_at?: string;
  build_seconds?: number;
  data_through?: { orders: string; dispatches: string; returns: string };
  data_window?: { as_of: string; data_start: string; source: string };
  as_of: string | null;
  freight: { loaded: boolean; message: string; rows?: number; reason?: "no_key" };
  ask: { llm_configured: boolean };
};

export type ToolCallRecord = {
  name: string;
  args: Record<string, unknown>;
  error?: string;
  output?: unknown;
};

export type AskStatus =
  | "answered"
  | "refused"
  | "cannot_answer"
  | "blocked"
  | "failed"
  | "declined"
  | "incomplete";

export type AskResult = {
  status: AskStatus;
  answer: string;
  question: string;
  scope: Scope;
  tool_calls: ToolCallRecord[];
  grounding?: { ok: boolean; checked: string[]; unmatched: string[] };
  as_of?: string;
  model?: string;
  served_by?: string[];
  prompt_version?: string;
};

export type Transcript = {
  case: string;
  question: string;
  view: string;
  recorded_at: string;
  model: string;
  served_by?: string[];
  prompt_version: string;
  data_as_of: string;
  passed: boolean;
  problems: string[];
  status: AskStatus;
  answer: string;
  tool_calls: ToolCallRecord[];
  grounding?: { ok: boolean; checked: string[]; unmatched: string[] };
};

export type Transcripts = { recorded: boolean; transcripts: Transcript[]; message: string | null };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export type Params = Record<string, string | number | null | undefined>;

export function url(path: string, params: Params = {}): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== null && v !== undefined && v !== "") q.set(k, String(v));
  }
  const s = q.toString();
  return s ? `${path}?${s}` : path;
}

export async function getJson<T>(path: string, params: Params, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url(path, params), { signal });
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    // The API's errors carry a readable message (e.g. "out of scope: this view is limited to
    // South"); show it as is.
    throw new ApiError(res.status, body?.message ?? `${res.status} ${res.statusText}`);
  }
  return body as T;
}

export async function postJson<T>(path: string, params: Params, body: unknown): Promise<T> {
  const res = await fetch(url(path, params), {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(res.status, data?.message ?? `${res.status} ${res.statusText}`);
  }
  return data as T;
}
