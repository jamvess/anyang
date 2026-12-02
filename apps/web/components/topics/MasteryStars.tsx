import { useId } from "react";
import { topicStrings as t } from "./strings";

// Spec: specs/features/planner/self-rating-web.md §2.2 · how well the learner knows a topic, 1–5 (PM-08).

/** A display value: the API's self_rating.max_stars is 5 and is not sent (spec §10 item 1). */
export const MASTERY_STARS_MAX = 5;
const STARS = Array.from({ length: MASTERY_STARS_MAX }, (_, k) => k + 1);

const known = (v: number) => Number.isInteger(v) && v >= 1 && v <= MASTERY_STARS_MAX;

/** A star glyph; screen readers get the count from the label around it, not the glyphs. */
function Star({ on }: { on: boolean }) {
  return on ? (
    <span data-star data-star-on aria-hidden="true" className="text-amber-500">
      ★
    </span>
  ) : (
    <span data-star aria-hidden="true" className="text-zinc-300">
      ★
    </span>
  );
}

/** Read-only stars, e.g. on the progress card. */
export function MasteryStars({ value }: { value: number }) {
  const ok = known(value);
  return (
    // role="img": a plain span's aria-label is not read out (self-review).
    <span role="img" className="text-xs tracking-wider" aria-label={ok ? t.masteryLabel(value) : t.masteryUnknown}>
      {STARS.map((n) => (
        <Star key={n} on={ok && n <= value} />
      ))}
    </span>
  );
}

/** Stars the learner picks: five radios in a fieldset named for the topic. */
export function MasteryStarsInput({ topicName, value, disabled = false, onPick }: {
  topicName: string;
  value: number;
  disabled?: boolean;
  onPick: (stars: number) => void;
}) {
  // One radio group per input, whatever the topic's name (two topics may share a name · self-review).
  const group = useId();
  return (
    <fieldset className="flex items-center gap-0.5">
      <legend className="sr-only">{t.masteryLegend(topicName)}</legend>
      {STARS.map((n) => (
        <label key={n} className="cursor-pointer text-lg leading-none has-[:focus-visible]:outline has-[:focus-visible]:outline-2">
          <input
            type="radio"
            name={group}
            value={n}
            checked={value === n}
            // While saving, the picked star stays enabled so keyboard focus is not lost (self-review).
            disabled={disabled && n !== value}
            onChange={() => onPick(n)}
            aria-label={t.starOption(n)}
            className="sr-only"
          />
          <Star on={n <= value} />
        </label>
      ))}
    </fieldset>
  );
}
