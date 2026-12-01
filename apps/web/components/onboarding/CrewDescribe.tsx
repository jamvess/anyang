"use client";

import { type FormEvent, useId, useRef, useState } from "react";
import type { components } from "@/lib/api";
import { apiFetch } from "@/lib/auth";
import {
  type BuddyPreset,
  buddyOf,
  crewQuery,
  NO_BUDDY_BODY,
  saveCrew,
  type TutorPreset,
  tutorOf,
  usePresets,
} from "./crew";
import { onboardingStrings as t } from "./strings";

type Kind = "tutor" | "buddy";
type Draft = components["schemas"]["PersonaDraft"];
type TutorParams = components["schemas"]["TutorParams"];
type BuddyParams = components["schemas"]["BuddyParams"];
type Props = { navigate: (href: string) => void; tutor?: string; buddy?: string };

/** One box: what was typed, the preview of that exact text, and its error (§2.2 items 3–4). */
type Section = {
  text: string;
  draft: (Draft & { forText: string }) | null;
  busy: boolean;
  error: { text: string; down: boolean } | null;
};
const empty: Section = { text: "", draft: null, busy: false, error: null };

/** The alert of a refused preview (§2.2 item 3): the API's message, else the page's own. */
async function previewError(res: Response | null): Promise<Section["error"]> {
  const body = res ? await res.json().catch(() => null) : null;
  const message: unknown = body?.error?.message;
  const own = typeof message === "string" && message.trim() !== "" ? message : null;
  if (res && (res.status === 422 || res.status === 429)) return { text: own ?? t.extractRefused, down: false };
  return { text: own ?? t.extractDown, down: true };
}

/**
 * S05 · describe the tutor and the buddy (spec: specs/features/platform/onboarding-crew.md §2.2 ·
 * UM-05, UM-07). Tests pass their own `navigate`; `tutor` and `buddy` are the page's query.
 */
export function CrewDescribe({ navigate, tutor, buddy }: Props) {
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
    <Describe
      navigate={navigate}
      tutor={tutorOf(load.presets, tutor)}
      buddy={buddyOf(load.presets, buddy)}
    />
  );
}

function Describe({ navigate, tutor, buddy }: {
  navigate: (href: string) => void;
  tutor: TutorPreset;
  buddy: BuddyPreset | null;
}) {
  const [sections, setSections] = useState<Record<Kind, Section>>({ tutor: empty, buddy: empty });
  const [saving, setSaving] = useState(false);
  const [saveFailed, setSaveFailed] = useState(false);
  const busy = useRef(false);
  const kinds: Kind[] = buddy ? ["tutor", "buddy"] : ["tutor"];

  const update = (kind: Kind, change: Partial<Section>) =>
    setSections((s) => ({ ...s, [kind]: { ...s[kind], ...change } }));
  // A reply is applied only while the box still holds the text that was sent; otherwise it is
  // dropped, so a late reply cannot attach a preview or an alert to other text (self-review).
  const settle = (kind: Kind, text: string, change: Partial<Section>) =>
    setSections((s) =>
      ({ ...s, [kind]: s[kind].text === text ? { ...s[kind], busy: false, ...change } : { ...s[kind], busy: false } }),
    );

  async function preview(kind: Kind) {
    const text = sections[kind].text;
    update(kind, { busy: true, error: null });
    const base = kind === "tutor" ? tutor : buddy!;
    let res: Response | null = null;
    try {
      res = await apiFetch("/personas/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind, description: text, base_preset_id: base.id }),
      });
      if (res.ok) {
        const draft: Draft = await res.json();
        settle(kind, text, { draft: { ...draft, forText: text } });
        return;
      }
      if (res.status === 401) {
        settle(kind, text, {});
        return;
      }
    } catch {
      res = null;
    }
    const error = await previewError(res);
    settle(kind, text, { error });
  }

  // Every box with text has a preview of that text, and at least one box has text (§2.2 item 5).
  const written = kinds.filter((k) => sections[k].text.trim() !== "");
  const current = (k: Kind) => (sections[k].draft?.forText === sections[k].text ? sections[k].draft : null);
  const ready =
    written.length > 0 && written.every((k) => current(k) !== null) && kinds.every((k) => !sections[k].busy);

  async function save(withPresetsOnly: boolean) {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setSaveFailed(false);
    // Only a preview of the text now in the box, and only for a box with text (§2.2 item 5).
    const draftOf = (k: Kind) => (withPresetsOnly || sections[k].text.trim() === "" ? null : current(k));
    const tutorDraft = draftOf("tutor");
    const buddyDraft = draftOf("buddy");
    const result = await saveCrew(
      {
        params: (tutorDraft?.params as TutorParams | undefined) ?? tutor.params,
        description: tutorDraft ? sections.tutor.text : null,
      },
      buddy
        ? {
            enabled: true,
            params: (buddyDraft?.params as BuddyParams | undefined) ?? buddy.params,
            description: buddyDraft ? sections.buddy.text : null,
          }
        : NO_BUDDY_BODY,
    );
    if (result === "ok") {
      navigate("/"); // stays busy until the next page shows, so a second press saves nothing
      return;
    }
    busy.current = false;
    setSaving(false);
    if (result === "failed") setSaveFailed(true);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (ready) void save(false);
  }

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-6 p-8">
      <header className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold text-zinc-900">{t.describeTitle}</h1>
        <p className="text-sm text-zinc-600">{t.describeIntro}</p>
      </header>
      <form onSubmit={submit} className="flex flex-col gap-6">
        {kinds.map((kind) => (
          <Box
            key={kind}
            kind={kind}
            section={sections[kind]}
            locked={saving}
            onText={(text) => update(kind, { text, draft: null, error: null })}
            onPreview={() => preview(kind)}
            onUsePresets={() => save(true)}
          />
        ))}
        {saveFailed && (
          <p role="alert" className="text-sm text-red-700">
            {t.saveFailed}
          </p>
        )}
        <div className="flex flex-col gap-2">
          <div className="flex gap-3">
            <button
              type="button"
              disabled={saving}
              onClick={() => navigate(`/setup/crew?${crewQuery(tutor, buddy)}`)}
              className="rounded-md border border-zinc-300 px-4 py-2 disabled:opacity-60"
            >
              {t.back}
            </button>
            <button
              type="submit"
              disabled={!ready || saving}
              className="rounded-md bg-zinc-900 px-4 py-2 text-white disabled:opacity-60"
            >
              {saving ? t.saving : t.saveNext}
            </button>
          </div>
          {written.length > 0 && !ready && <p className="text-sm text-zinc-600">{t.previewFirst}</p>}
        </div>
      </form>
    </main>
  );
}

function Box({ kind, section, locked, onText, onPreview, onUsePresets }: {
  kind: Kind;
  section: Section;
  locked: boolean;
  onText: (text: string) => void;
  onPreview: () => void;
  onUsePresets: () => void;
}) {
  const id = useId();
  const hintsId = useId();
  const draft = section.draft?.forText === section.text ? section.draft : null;
  return (
    <section className="flex flex-col gap-3 rounded-lg border border-zinc-200 p-4">
      <label htmlFor={id} className="font-medium text-zinc-900">
        {kind === "tutor" ? t.tutorDescribe : t.buddyDescribe}
      </label>
      <textarea
        id={id}
        rows={4}
        value={section.text}
        aria-describedby={hintsId}
        onChange={(e) => onText(e.target.value)}
        className="rounded-md border border-zinc-300 px-3 py-2"
      />
      <div id={hintsId} className="text-sm text-zinc-600">
        <p>{t.hintsTitle}</p>
        <ul className="list-inside list-disc">
          {(kind === "tutor" ? t.tutorHints : t.buddyHints).map((h) => (
            <li key={h}>{h}</li>
          ))}
        </ul>
      </div>
      <button
        type="button"
        onClick={onPreview}
        disabled={section.text.trim() === "" || section.busy || locked || draft !== null}
        className="self-start rounded-md border border-zinc-300 px-3 py-1 text-sm disabled:opacity-60"
      >
        {section.busy ? t.previewing : t.preview}
      </button>
      {draft && (
        <div role="status" className="flex flex-col gap-1 rounded-md bg-zinc-50 p-3 text-sm">
          <span className="text-zinc-600">{t.willSay(draft.params.name)}</span>
          <span className="text-zinc-900">“{draft.sample}”</span>
        </div>
      )}
      {draft && draft.refused.length > 0 && (
        <p className="text-sm text-amber-800">{t.refused(draft.refused)}</p>
      )}
      {section.error && (
        <div className="flex flex-col items-start gap-2">
          <p role="alert" className="text-sm text-red-700">
            {section.error.text}
          </p>
          <div className="flex gap-3">
            <button type="button" onClick={onPreview} disabled={locked} className="text-sm underline">
              {t.retry}
            </button>
            {section.error.down && (
              <button type="button" onClick={onUsePresets} disabled={locked} className="text-sm underline">
                {t.usePresets}
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
