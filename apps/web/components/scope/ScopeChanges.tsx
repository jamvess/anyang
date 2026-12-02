"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { components } from "@/lib/api";
import { ImportanceTag, importanceWord } from "@/components/topics/ImportanceTag";
import { ApiError, confirmScope, getJSON, isAuthRedirect } from "./scopeApi";
import { changesStrings as t } from "./changesStrings";

// Spec: specs/features/scope/scope-chat-web.md §2.5 · wireframe S14 (SM-08). Each row is one change of
// GET /scope/changes as the API sent it; `before` / `after` use the key `importance` (api.md v1.28 · §10 item 4).

type Scope = components["schemas"]["Scope"];
type Change = components["schemas"]["ScopeChange"];

type Load =
  | { kind: "loading" }
  | { kind: "ready"; scope: Scope; changes: Change[] }
  | { kind: "notFound" }
  | { kind: "notReady" }
  | { kind: "failed" }
  | { kind: "login" };

const field = (obj: Change["before"], key: string): unknown => (obj && typeof obj === "object" ? obj[key] : undefined);
const text = (v: unknown) => (typeof v === "string" && v.trim() !== "" ? v : null);
const int = (v: unknown) => (typeof v === "number" && Number.isInteger(v) ? v : null);
/** Importance as words: 0 is "ไม่เอา" (wireframe S14); anything else unknown is null. */
const importance = (v: unknown) => (v === 0 ? t.excluded : importanceWord(v));

/** "before → after" of a change (§2.5 item 3), or "เปลี่ยนแล้ว" when its values cannot be read. */
function describe(c: Change): string {
  switch (c.op) {
    case "set_importance":
    case "exclude":
    case "include": {
      const b = importance(field(c.before, "importance"));
      const a = importance(field(c.after, "importance"));
      return b && a ? t.arrow(b, a) : t.changed;
    }
    case "rename": {
      const b = text(field(c.before, "name"));
      const a = text(field(c.after, "name"));
      return b && a ? t.arrow(b, a) : t.changed;
    }
    case "reorder": {
      const b = int(field(c.before, "order"));
      const a = int(field(c.after, "order"));
      return b !== null && a !== null ? t.reorder(b, a) : t.changed;
    }
    case "add_topic": {
      const w = importanceWord(field(c.after, "importance"));
      return w ? t.added(w) : t.changed;
    }
    case "exclude_skill": {
      const s = text(field(c.before, "skill_name"));
      return s ? t.skillOut(s) : t.changed;
    }
    case "include_skill": {
      const s = text(field(c.after, "skill_name"));
      return s ? t.skillIn(s) : t.changed;
    }
    default:
      return t.changed;
  }
}

export function ScopeChanges({ prepId, navigate }: { prepId: string; navigate: (href: string) => void }) {
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<null | "empty" | "failed">(null);
  const sending = useRef(false);
  const room = `/preps/${prepId}/room`;

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getJSON<Scope>(`/exam-preps/${prepId}/scope`, controller.signal),
      getJSON<Change[]>(`/exam-preps/${prepId}/scope/changes`, controller.signal),
    ]).then(
      ([scope, changes]) => {
        if (controller.signal.aborted) return;
        setLoad({ kind: "ready", scope, changes });
        // A message of an earlier visit does not belong to this summary (as S12 · self-review).
        setConfirmError(null);
      },
      (e) => {
        if (controller.signal.aborted) return;
        if (isAuthRedirect(e)) setLoad({ kind: "login" });
        else if (e instanceof ApiError && e.status === 404) setLoad({ kind: "notFound" });
        else if (e instanceof ApiError && e.code === "scope_not_ready") setLoad({ kind: "notReady" });
        // A failed refresh of a page shown again keeps the summary on screen (as S12 · self-review).
        else setLoad((prev) => (prev.kind === "ready" ? prev : { kind: "failed" }));
      },
    );
    return () => controller.abort();
  }, [prepId, attempt]);

  function retry() {
    setLoad({ kind: "loading" });
    setAttempt((n) => n + 1);
  }

  async function confirm() {
    // Checked and set at once, so a second click before a re-render sends nothing.
    if (sending.current) return;
    sending.current = true;
    setConfirming(true);
    setConfirmError(null);
    const result = await confirmScope(prepId);
    // 401: the button stays locked while the page leaves for login.
    if (result === "login") return;
    sending.current = false;
    setConfirming(false);
    if (result === "room") navigate(room);
    else setConfirmError(result);
  }

  if (load.kind === "loading" || load.kind === "login") {
    return <p className="p-8 text-sm text-zinc-600">{t.loading}</p>;
  }
  if (load.kind === "notFound" || load.kind === "notReady") {
    return (
      <div className="flex flex-col items-start gap-2 p-8 text-sm">
        <p>{load.kind === "notFound" ? t.notFound : t.notReady}</p>
        {load.kind === "notReady" && (
          <button type="button" onClick={retry} className="underline">
            {t.retry}
          </button>
        )}
        <Link href="/" className="underline">
          {t.backHome}
        </Link>
      </div>
    );
  }
  if (load.kind === "failed") {
    return (
      <div className="p-8 text-sm">
        <p className="mb-2">{t.loadFailed}</p>
        <button type="button" onClick={retry} className="underline">
          {t.retry}
        </button>
      </div>
    );
  }

  const { scope, changes } = load;
  const final = scope.topics.filter((x) => x.stars !== 0).sort((a, b) => a.order - b.order);
  const confirmed = scope.status === "confirmed";

  return (
    <main className="mx-auto max-w-2xl px-8 py-8">
      <h1 className="text-lg font-semibold">{t.title}</h1>
      <p className="mb-4 text-sm text-zinc-500">{t.subtitle}</p>

      {changes.length === 0 ? (
        <p className="text-sm text-zinc-500">{t.noChanges}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {changes.map((c) => (
            <li key={c.id} data-change-id={c.id} className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm">
              <p>
                <span className="font-medium">{c.topic_name}</span>
                <span className="ml-2 font-semibold text-indigo-800">{describe(c)}</span>
                {c.actor === "system" && (
                  <span className="ml-2 rounded bg-white px-1.5 py-0.5 text-[10px] text-zinc-500">{t.bySystem}</span>
                )}
              </p>
              {c.actor !== "system" && c.reason && <p className="text-xs text-zinc-600">{t.because(c.reason)}</p>}
            </li>
          ))}
        </ul>
      )}

      <h2 className="mt-6 mb-2 font-mono text-xs text-zinc-500">{t.finalScope(final.length)}</h2>
      <ol className="flex flex-col divide-y divide-zinc-100 rounded-xl border border-zinc-200 bg-white">
        {final.map((x) => (
          <li key={x.id} data-final-topic={x.id} className="flex items-center gap-3 px-4 py-2 text-sm">
            <span className="w-6 font-mono text-xs text-zinc-400">{x.order}</span>
            <span className="flex-1">{x.name}</span>
            <ImportanceTag value={x.stars} />
          </li>
        ))}
      </ol>

      {confirmed ? (
        <div className="mt-6 text-sm">
          <p className="mb-1 text-zinc-500">{t.confirmed}</p>
          <Link href={room} className="underline">
            {t.toRoom}
          </Link>
        </div>
      ) : (
        <div className="mt-6">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => navigate(`/preps/${prepId}/scope?edit=1`)}
              className="rounded-lg border border-zinc-300 px-4 py-2 text-sm"
            >
              {t.back}
            </button>
            <button
              type="button"
              disabled={confirming}
              onClick={() => void confirm()}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm text-white disabled:opacity-40"
            >
              {t.confirm}
            </button>
          </div>
          {confirmError && (
            <p role="alert" className="mt-1 text-xs text-red-700">
              {confirmError === "empty" ? t.scopeEmpty : t.confirmFailed}
            </p>
          )}
          <p className="mt-2 text-xs text-zinc-400">{t.confirmHint}</p>
        </div>
      )}
    </main>
  );
}
