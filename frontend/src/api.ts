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
  major: boolean;
  count: number;
  out_of: number;
  summary: string;
  count_text: string;
  handling: string;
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
  freight: { loaded: boolean; message: string; rows?: number };
};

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
