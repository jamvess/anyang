"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import type { components } from "@/lib/api";
import { apiFetch } from "@/lib/auth";
import { settingsStrings as t } from "./strings";

type Profile = components["schemas"]["Profile"];
type ProfilePatch = components["schemas"]["ProfilePatch"];
type Load = { kind: "loading" } | { kind: "ready" } | { kind: "failed" };
type Note = { kind: "status" | "alert"; text: string } | null;

/** The alert of a refused save (spec §2.1 item 6): the API's own Thai message of a 422. */
async function refusedText(res: Response): Promise<string> {
  if (res.status !== 422) return t.saveFailed;
  const body = await res.json().catch(() => null);
  const message: unknown = body?.error?.message;
  return typeof message === "string" && message.trim() !== "" ? message : t.invalid;
}

/**
 * The name the tutor calls the user (spec: specs/features/platform/settings-page.md §2.1 · UM-08,
 * UM-09). Reads GET /me/profile, saves PATCH /me/profile with what was typed: the API trims it,
 * decides the rule and stores a blank as null.
 */
export function SettingsForm() {
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [nickname, setNickname] = useState("");
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState<Note>(null);
  // Set at once, so a second press or Enter before React re-renders still sends one PATCH (AC-11).
  const busy = useRef(false);
  const hintId = useId();

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      try {
        const res = await apiFetch("/me/profile", { signal: controller.signal });
        if (res.status === 401) return; // apiFetch is on its way to the login page
        if (!res.ok) throw new Error(`API ${res.status}`);
        const profile: Profile = await res.json();
        setNickname(profile.nickname ?? "");
        setLoad({ kind: "ready" });
      } catch {
        if (!controller.signal.aborted) setLoad({ kind: "failed" });
      }
    })();
    return () => controller.abort();
  }, [attempt]);

  function retry() {
    setLoad({ kind: "loading" });
    setAttempt((n) => n + 1);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setNote(null);
    const body: ProfilePatch = { nickname };
    try {
      const res = await apiFetch("/me/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.ok) {
        const profile: Profile = await res.json();
        setNickname(profile.nickname ?? "");
        setNote({ kind: "status", text: profile.nickname ? t.saved : t.savedCleared });
      } else if (res.status !== 401) {
        setNote({ kind: "alert", text: await refusedText(res) });
      }
    } catch {
      setNote({ kind: "alert", text: t.saveFailed });
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-8">
      <header className="flex items-center justify-between">
        <h1 className="text-xl font-semibold text-zinc-900">{t.title}</h1>
        <Link href="/" className="text-sm text-zinc-600 underline">
          {t.back}
        </Link>
      </header>
      {load.kind === "loading" && <p className="text-sm text-zinc-600">{t.loading}</p>}
      {load.kind === "failed" && (
        <div className="flex flex-col items-start gap-2">
          <p role="alert" className="text-sm text-red-700">
            {t.loadFailed}
          </p>
          <button type="button" onClick={retry} className="rounded-md border border-zinc-300 px-3 py-1 text-sm">
            {t.retry}
          </button>
        </div>
      )}
      {load.kind === "ready" && (
        <form onSubmit={save} className="flex flex-col gap-3">
          <label htmlFor="settings-nickname" className="text-sm font-medium text-zinc-900">
            {t.nickname}
          </label>
          <input
            id="settings-nickname"
            type="text"
            autoComplete="nickname"
            value={nickname}
            placeholder={t.nicknamePlaceholder}
            aria-describedby={hintId}
            onChange={(e) => {
              setNickname(e.target.value);
              setNote(null);
            }}
            className="rounded-md border border-zinc-300 px-3 py-2"
          />
          <p id={hintId} className="text-sm text-zinc-600">
            {t.nicknameHint}
          </p>
          <button
            type="submit"
            disabled={saving}
            className="self-start rounded-md bg-zinc-900 px-4 py-2 text-white disabled:opacity-60"
          >
            {saving ? t.saving : t.save}
          </button>
          {note?.kind === "status" && (
            <p role="status" className="text-sm text-green-700">
              {note.text}
            </p>
          )}
          {note?.kind === "alert" && (
            <p role="alert" className="text-sm text-red-700">
              {note.text}
            </p>
          )}
        </form>
      )}
    </main>
  );
}
