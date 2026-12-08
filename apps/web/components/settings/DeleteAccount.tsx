"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useLayoutEffect, useRef, useState } from "react";
import { apiFetch } from "@/lib/auth";
import { createClient } from "@/lib/supabase";
import { deleteStrings as t } from "./deleteStrings";

type Result = null | "stub" | "failed";

/**
 * Delete the account (spec: specs/features/platform/delete-account.md · UM-10). The user types
 * "ลบบัญชี" to enable the button; DELETE /me, then sign out and go to the login page. A stub
 * answer (X-Stub) deleted nothing, so the user stays signed in and is told so (§10 item 4).
 * Tests pass their own `navigate`.
 */
export function DeleteAccount({ navigate }: { navigate: (href: string) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result>(null);
  // Set at once, so a second click or Enter before a re-render sends nothing (AC-8).
  const sending = useRef(false);

  // Next shows this page again with its old state: start clean each time (AC-11). Before paint,
  // so the old message does not flash (self-review).
  useLayoutEffect(() => {
    if (sending.current) return;
    setText("");
    setResult(null);
  }, []);

  const ready = !busy && text.trim() === t.phrase;

  function unlock(next: Result) {
    sending.current = false;
    setBusy(false);
    setResult(next);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending.current || text.trim() !== t.phrase) return;
    sending.current = true;
    setBusy(true);
    setResult(null);
    let res: Response;
    try {
      res = await apiFetch("/me", { method: "DELETE" });
    } catch {
      unlock("failed");
      return;
    }
    // 401: apiFetch is on its way to the login page; the button stays locked (AC-10).
    if (res.status === 401) return;
    // Only 204 means deleted (api.md); another 2xx (e.g. a 202 job) is not "done" (self-review).
    if (res.status !== 204) {
      unlock("failed");
      return;
    }
    if (res.headers.get("X-Stub") === "true") {
      setText("");
      unlock("stub");
      return;
    }
    try {
      // This browser only, as /logout; the account is gone, so other devices cannot use the API.
      await createClient().auth.signOut({ scope: "local" });
    } catch {
      // Go to the login page all the same (AC-6).
    }
    // Clean for the next visit: Next keeps this page hidden with its state (self-review).
    setText("");
    unlock(null);
    navigate("/login?deleted=1");
  }

  return (
    <main className="mx-auto flex w-full max-w-lg flex-col gap-4 p-8">
      <h1 className="text-xl font-semibold text-zinc-900">{t.title}</h1>
      <div className="flex flex-col gap-1 text-sm text-zinc-700">
        <p>{t.lostIntro}</p>
        <p>{t.lost}</p>
        <p id="delete-no-undo" className="font-semibold text-red-700">
          {t.noUndo}
        </p>
      </div>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <label className="flex flex-col gap-1 text-sm text-zinc-700">
          {t.input}
          <input
            type="text"
            value={text}
            disabled={busy}
            autoComplete="off"
            onChange={(e) => setText(e.target.value)}
            className="rounded-md border border-zinc-300 px-3 py-2 text-base text-zinc-900 disabled:bg-zinc-100"
          />
        </label>
        <div className="flex items-center gap-4">
          <button
            type="submit"
            disabled={!ready}
            aria-describedby="delete-no-undo"
            className="rounded-md bg-red-700 px-4 py-2 text-white disabled:cursor-not-allowed disabled:bg-zinc-300"
          >
            {busy ? t.submitting : t.submit}
          </button>
          {busy ? (
            <span aria-disabled="true" className="text-sm text-zinc-400">
              {t.cancel}
            </span>
          ) : (
            <Link href="/" className="text-sm text-zinc-600 underline">
              {t.cancel}
            </Link>
          )}
        </div>
      </form>
      {result === "stub" && (
        <p role="status" className="text-sm text-zinc-700">
          {t.stub}
        </p>
      )}
      {result === "failed" && (
        <p role="alert" className="text-sm text-red-700">
          {t.failed}
        </p>
      )}
    </main>
  );
}

/** The route's wrapper: Next's router as `navigate` (replace, so Back does not return here). */
export function DeleteAccountRoute() {
  const router = useRouter();
  const navigate = useCallback((href: string) => router.replace(href), [router]);
  return <DeleteAccount navigate={navigate} />;
}
