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

/** A tile's freshness: its data date and the store it was read from. */
export type Stamp = { asOf: string | null | undefined; builtAt: string | null | undefined };

export function freshness(
  asOf: string | null | undefined,
  builtAt: string | null | undefined,
): Stamp {
  return { asOf, builtAt };
}

export function freshnessText(s: Stamp): string {
  return `Data as of ${day(s.asOf)} · store built ${stamp(s.builtAt)}`;
}

const sameTime = (a: string | null | undefined, b: string | null | undefined) =>
  (a ?? null) === (b ?? null) || (!!a && !!b && Date.parse(a) === Date.parse(b));

/** True when a tile's data is not what the header says (e.g. fetched before a rebuild). */
export function differs(tile: Stamp, header: Stamp | null): boolean {
  if (!header) return true;
  return (
    day(tile.asOf) !== day(header.asOf) || !sameTime(tile.builtAt, header.builtAt)
  );
}
