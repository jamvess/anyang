"use client";

import { type FormEvent, useRef, useState } from "react";
import {
  type BuddyPreset,
  buddyOf,
  crewQuery,
  NO_BUDDY,
  NO_BUDDY_BODY,
  type Presets,
  saveCrew,
  type TutorPreset,
  tutorOf,
  usePresets,
} from "./crew";
import { onboardingStrings as t } from "./strings";

type Props = { navigate: (href: string) => void; tutor?: string; buddy?: string };

const card =
  "flex cursor-pointer items-start gap-3 rounded-lg border border-zinc-200 p-4 has-[:checked]:border-zinc-900 has-[:checked]:bg-zinc-50";

function Option({ name, value, checked, onPick, title, sample }: {
  name: string;
  value: string;
  checked: boolean;
  onPick: () => void;
  title: string;
  sample: string;
}) {
  return (
    <label className={card}>
      <input type="radio" name={name} value={value} checked={checked} onChange={onPick} className="mt-1" />
      <span className="flex flex-col gap-1">
        <span className="font-medium text-zinc-900">{title}</span>
        <span className="text-sm text-zinc-600">“{sample}”</span>
      </span>
    </label>
  );
}

/**
 * S04 · choose the tutor and the buddy (spec: specs/features/platform/onboarding-crew.md §2.1 ·
 * UM-03, UM-04). Tests pass their own `navigate`; `tutor` and `buddy` are the page's query.
 */
export function CrewPicker({ navigate, tutor, buddy }: Props) {
  const [load, retry] = usePresets();
  if (load.kind === "loading") return <p className="p-8 text-sm text-zinc-600">{t.loading}</p>;
  if (load.kind === "failed") {
    return (
      <div className="flex flex-col items-start gap-2 p-8">
        <p role="alert" className="text-sm text-red-700">
          {t.loadFailed}
        </p>
        <button type="button" onClick={retry} className="rounded-md border border-zinc-300 px-3 py-1 text-sm">
          {t.retryLoad}
        </button>
      </div>
    );
  }
  return (
    <Picker
      presets={load.presets}
      navigate={navigate}
      tutor={tutorOf(load.presets, tutor)}
      buddy={buddyOf(load.presets, buddy)}
    />
  );
}

function Picker({ presets, navigate, tutor: firstTutor, buddy: firstBuddy }: {
  presets: Presets;
  navigate: (href: string) => void;
  tutor: TutorPreset;
  buddy: BuddyPreset | null;
}) {
  const [tutor, setTutor] = useState(firstTutor);
  const [buddy, setBuddy] = useState(firstBuddy);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);
  // Set at once, so a second press or Enter before React re-renders still saves once (AC-9).
  const busy = useRef(false);

  async function useThese(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setFailed(false);
    const result = await saveCrew(
      { params: tutor.params, description: null },
      buddy ? { enabled: true, params: buddy.params, description: null } : NO_BUDDY_BODY,
    );
    if (result === "ok") {
      navigate("/"); // stays busy until the next page shows, so a second press saves nothing
      return;
    }
    busy.current = false;
    setSaving(false);
    if (result === "failed") setFailed(true);
  }

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-6 p-8">
      <header className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold text-zinc-900">{t.crewTitle}</h1>
        <p className="text-sm text-zinc-600">{t.crewIntro}</p>
      </header>
      <form onSubmit={useThese} className="flex flex-col gap-6">
        <fieldset className="flex flex-col gap-3">
          <legend className="mb-3 text-sm font-medium text-zinc-900">{t.tutors}</legend>
          {presets.tutors.map((p) => (
            <Option
              key={p.id}
              name="tutor"
              value={p.id}
              checked={tutor.id === p.id}
              onPick={() => setTutor(p)}
              title={`${p.params.name} · ${p.title}`}
              sample={p.sample}
            />
          ))}
        </fieldset>
        <fieldset className="flex flex-col gap-3">
          <legend className="mb-3 text-sm font-medium text-zinc-900">{t.buddies}</legend>
          {presets.buddies.map((p) => (
            <Option
              key={p.id}
              name="buddy"
              value={p.id}
              checked={buddy?.id === p.id}
              onPick={() => setBuddy(p)}
              title={`${p.params.name} · ${p.title}`}
              sample={p.sample}
            />
          ))}
          <label className={card}>
            <input
              type="radio"
              name="buddy"
              value={NO_BUDDY}
              checked={buddy === null}
              onChange={() => setBuddy(null)}
              className="mt-1"
            />
            <span className="flex flex-col gap-1">
              <span className="font-medium text-zinc-900">{t.noBuddy}</span>
              <span className="text-sm text-zinc-600">{t.noBuddyNote}</span>
            </span>
          </label>
        </fieldset>
        {failed && (
          <p role="alert" className="text-sm text-red-700">
            {t.saveFailed}
          </p>
        )}
        <div className="flex gap-3">
          <button
            type="button"
            disabled={saving}
            onClick={() => navigate(`/setup/crew/custom?${crewQuery(tutor, buddy)}`)}
            className="rounded-md border border-zinc-300 px-4 py-2 disabled:opacity-60"
          >
            {t.custom}
          </button>
          <button
            type="submit"
            disabled={saving}
            className="rounded-md bg-zinc-900 px-4 py-2 text-white disabled:opacity-60"
          >
            {saving ? t.saving : t.useThese}
          </button>
        </div>
      </form>
    </main>
  );
}
