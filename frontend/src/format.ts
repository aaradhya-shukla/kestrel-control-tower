/** "2026-06-30" -> "30 Jun 2026" */
export function day(iso: string | null | undefined): string {
  if (!iso) return "n/a";
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** A timestamp in the viewer's local time: "30 Jun 2026, 14:05". */
export function stamp(iso: string | null | undefined): string {
  if (!iso) return "n/a";
  return new Date(iso).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function freshness(asOf: string | null | undefined, builtAt: string | null | undefined) {
  return `Data as of ${day(asOf)} · store built ${stamp(builtAt)}`;
}
