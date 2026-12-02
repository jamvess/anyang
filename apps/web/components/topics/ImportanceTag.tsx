import { topicStrings as t } from "./strings";

// Spec: specs/features/planner/self-rating-web.md §2.1 · importance 0–3 from the API (SM-03), shown as a
// tag with a word, never colour alone. The value comes from the API; nothing is computed here.

const TAGS: Record<number, { word: string; bars: number; className: string }> = {
  3: { word: t.importanceHigh, bars: 3, className: "bg-orange-700 text-white" },
  2: { word: t.importanceMid, bars: 2, className: "bg-orange-100 text-orange-900" },
  1: { word: t.importanceLow, bars: 1, className: "bg-zinc-100 text-zinc-700" },
};

/** Three signal bars, `on` of them filled. */
function Bars({ on }: { on: number }) {
  return (
    <svg width="12" height="10" viewBox="0 0 14 12" aria-hidden="true">
      {[0, 1, 2].map((k) => (
        <rect key={k} x={k * 5} y={8 - k * 4} width="3" height={4 + k * 4} fill="currentColor" opacity={k < on ? 1 : 0.25} />
      ))}
    </svg>
  );
}

/** The tag's word for an importance value, or null when there is no tag (0, null, out of range). */
export function importanceWord(value: unknown): string | null {
  return typeof value === "number" ? (TAGS[value]?.word ?? null) : null;
}

export function ImportanceTag({ value }: { value: number | null | undefined }) {
  const tag = typeof value === "number" ? TAGS[value] : undefined;
  if (!tag) return null;
  return (
    <span
      data-importance
      role="img"
      aria-label={t.importanceLabel(tag.word)}
      className={`ml-2 inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${tag.className}`}
    >
      <Bars on={tag.bars} />
      {tag.word}
    </span>
  );
}
