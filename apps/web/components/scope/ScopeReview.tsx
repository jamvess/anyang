"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { components } from "@/lib/api";
import { MessageText } from "@/components/chat/MessageText";
import { ImportanceTag } from "@/components/topics/ImportanceTag";
import { MasteryStarsInput } from "@/components/topics/MasteryStars";
import { apiFetch } from "@/lib/auth";
import { scopeStrings as t } from "./strings";

// Spec: specs/features/scope/scope-review.md · wireframe S12, S38 · on the API of scope-db.md (§2 "ต่อ API จริง").
// Importance, order and reasons come from the API; this page only shows them (apps/web/CLAUDE.md).
// Importance tag and the learner's own stars: specs/features/planner/self-rating-web.md §2.4 (#185).

/** Question `text` uses `$…$` like room messages (OQ 7). */
type Question = components["schemas"]["PastQuestion"];
type Scope = components["schemas"]["Scope"];
type Sources = components["schemas"]["TopicSources"];

type Load =
  | { kind: "loading" }
  | { kind: "ready"; scope: Scope }
  | { kind: "notFound" }
  | { kind: "notReady" }
  | { kind: "failed" };
type SourcesState = { kind: "loading" } | { kind: "ready"; sources: Sources } | { kind: "failed" };
type ConfirmError = null | "failed" | "empty";
type ProgressTopic = components["schemas"]["ProgressTopic"];

/** Stars shown before the learner rates a topic (self-rating-web.md §2.4 item 3 · advisor: start at one). */
const FIRST_STARS = 1;


/** A refused request: its status and the API's error code (api.md Conventions). */
class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string | null,
  ) {
    super(`API ${status}${code ? ` ${code}` : ""}`);
  }
}

async function errorOf(res: Response): Promise<ApiError> {
  const body = await res.json().catch(() => null);
  return new ApiError(res.status, body?.error?.code ?? null);
}

async function getJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await apiFetch(path, { signal });
  if (!res.ok) throw await errorOf(res);
  return res.json();
}

/** 401: `apiFetch` is already on its way to the login page, so the page shows no error (AC-23). */
const isAuthRedirect = (e: unknown) => e instanceof ApiError && e.status === 401;

function Tag({ children }: { children: string }) {
  return <span className="ml-2 rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-[10px] text-zinc-500">{children}</span>;
}

function QuestionItem({ q }: { q: Question }) {
  return (
    <li data-question-id={q.id} className="flex gap-3 py-1 text-sm">
      <span className="w-40 shrink-0 font-mono text-xs text-zinc-400">{q.label}</span>
      <div className="min-w-0 flex-1">
        <MessageText content={q.text} />
        {q.map_note && <p className="text-xs text-zinc-400">{t.aiNote(q.map_note)}</p>}
      </div>
    </li>
  );
}

function TopicDetail({ id, state, onRetry }: { id: string; state: SourcesState | undefined; onRetry: () => void }) {
  return (
    <div data-topic-detail={id} className="px-4 pb-3 text-sm">
      {(!state || state.kind === "loading") && <p className="text-xs text-zinc-400">{t.sourcesLoading}</p>}
      {state?.kind === "failed" && (
        <p className="text-xs text-red-700">
          {t.sourcesFailed}{" "}
          <button type="button" onClick={onRetry} className="underline">
            {t.retry}
          </button>
        </p>
      )}
      {state?.kind === "ready" && (
        <>
          {state.sources.excerpts.map((e, i) => (
            <div key={i} className="mb-2">
              <p className="font-mono text-xs text-zinc-400">{t.fromSheet(e.material_name, e.page)}</p>
              {/* Sheet text is data from the user's file: plain text, never HTML (ai-orchestration §2.3.9). */}
              <p className="border-l-2 border-zinc-200 pl-2.5 text-xs text-zinc-600">{e.text}</p>
            </div>
          ))}
          {state.sources.questions.length === 0 ? (
            <p className="text-xs text-zinc-400">{t.noQuestions}</p>
          ) : (
            <>
              <p className="mt-2 font-mono text-xs text-zinc-400">{t.questions(state.sources.questions.length)}</p>
              <ul>
                {state.sources.questions.map((q) => (
                  <QuestionItem key={q.id} q={q} />
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </div>
  );
}

export function ScopeReview({ prepId, navigate }: { prepId: string; navigate: (href: string) => void }) {
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [sources, setSources] = useState<Record<string, SourcesState>>({});
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<ConfirmError>(null);
  const [ratings, setRatings] = useState<Record<string, number>>({});
  const [rating, setRating] = useState<Set<string>>(new Set());
  const [rateError, setRateError] = useState<Record<string, string>>({});
  const saving = useRef<Set<string>>(new Set());
  const room = `/preps/${prepId}/room`;

  // Runs again each time Next shows this page again (it hides pages with <Activity>), so a scope
  // confirmed meanwhile is read-only (AC-24); leaving the page aborts the request.
  useEffect(() => {
    const controller = new AbortController();
    getJSON<Scope>(`/exam-preps/${prepId}/scope`, controller.signal).then(
      (scope) => {
        if (controller.signal.aborted) return;
        setLoad({ kind: "ready", scope });
        // A message of an earlier visit does not belong to this scope (self-review PR #141).
        setConfirmError(null);
      },
      (e) => {
        if (controller.signal.aborted || isAuthRedirect(e)) return;
        if (e instanceof ApiError && e.status === 404) setLoad({ kind: "notFound" });
        else if (e instanceof ApiError && e.code === "scope_not_ready") setLoad({ kind: "notReady" });
        // A failed refresh of a page shown again keeps the scope on screen (self-review PR #141).
        else setLoad((prev) => (prev.kind === "ready" ? prev : { kind: "failed" }));
      },
    );
    return () => controller.abort();
  }, [prepId, attempt]);

  function reload() {
    setLoad({ kind: "loading" });
    setAttempt((n) => n + 1);
  }

  function fetchSources(id: string) {
    setSources((prev) => ({ ...prev, [id]: { kind: "loading" } }));
    getJSON<Sources>(`/topics/${id}/sources`).then(
      (s) => setSources((prev) => ({ ...prev, [id]: { kind: "ready", sources: s } })),
      (e) => {
        if (isAuthRedirect(e)) {
          // Not "failed" (AC-23), and not left "loading": reopening the topic asks again.
          setSources((prev) => {
            const next = { ...prev };
            delete next[id];
            return next;
          });
          return;
        }
        setSources((prev) => ({ ...prev, [id]: { kind: "failed" } }));
      },
    );
  }

  function toggle(id: string) {
    const opening = !open.has(id);
    setOpen((prev) => {
      const next = new Set(prev);
      if (opening) next.add(id);
      else next.delete(id);
      return next;
    });
    // Loaded once; reopening uses what is already there (AC-10).
    if (opening && !sources[id]) fetchSources(id);
  }

  const setOf = (id: string, on: boolean) =>
    setRating((prev) => {
      const next = new Set(prev);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });

  /** PUT …/self-rating (PM-08 · §2.4 item 4): shows the pick at once, then the API's stars. */
  async function rate(id: string, stars: number) {
    // Checked and set at once, so two quick picks before a re-render save once (self-review).
    if (saving.current.has(id)) return;
    saving.current.add(id);
    const before = ratings[id] ?? FIRST_STARS;
    setRatings((prev) => ({ ...prev, [id]: stars }));
    setRateError((prev) => {
      const next = { ...prev };
      delete next[id];
      return next;
    });
    setOf(id, true);
    let message: string | null = t.rateFailed;
    try {
      const res = await apiFetch(`/exam-preps/${prepId}/topics/${id}/self-rating`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stars }),
      });
      if (res.ok) {
        // Saved: a body that cannot be read keeps the pick instead of reporting a failure.
        const topic: ProgressTopic | null = await res.json().catch(() => null);
        if (topic) setRatings((prev) => ({ ...prev, [id]: topic.mastery_stars }));
        saving.current.delete(id);
        setOf(id, false);
        return;
      }
      if (res.status === 401) message = null; // apiFetch is on its way to the login page
      else if ((await errorOf(res)).code === "topic_excluded") message = t.rateExcluded;
    } catch {
      // a network error: the same message as a refused save
    }
    setRatings((prev) => ({ ...prev, [id]: before }));
    if (message) setRateError((prev) => ({ ...prev, [id]: message }));
    saving.current.delete(id);
    setOf(id, false);
  }

  async function confirm() {
    if (confirming) return;
    setConfirming(true);
    setConfirmError(null);
    try {
      const res = await apiFetch(`/exam-preps/${prepId}/scope/confirm`, { method: "POST" });
      // 401: the button stays disabled while apiFetch leaves for the login page (AC-23), so a
      // second click cannot send another confirm (self-review PR #141).
      if (res.status === 401) return;
      const code = res.ok ? null : (await errorOf(res)).code;
      // Next keeps this page hidden with its state: a later visit must not find the button stuck
      // (self-review PR #139, as the create form).
      setConfirming(false);
      // Confirmed already (another tab, a second click): that is what the user wanted (AC-22).
      if (res.ok || code === "scope_already_confirmed") navigate(room);
      else if (code === "scope_empty") setConfirmError("empty");
      else setConfirmError("failed");
    } catch {
      setConfirmError("failed");
      setConfirming(false);
    }
  }

  if (load.kind === "loading") return <p className="p-8 text-sm text-zinc-600">{t.loading}</p>;
  if (load.kind === "notFound") {
    return (
      <div className="p-8 text-sm">
        <p className="mb-2">{t.notFound}</p>
        <Link href="/" className="underline">
          {t.backHome}
        </Link>
      </div>
    );
  }
  if (load.kind === "notReady") {
    // api.md sends the user to the progress page (S11) until ingestion is done; it does not exist yet.
    return (
      <div className="flex flex-col items-start gap-2 p-8 text-sm">
        <p>{t.notReady}</p>
        <button type="button" onClick={reload} className="underline">
          {t.retry}
        </button>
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
        <button type="button" onClick={reload} className="underline">
          {t.retry}
        </button>
      </div>
    );
  }

  const { scope } = load;
  // Zero-star topics (excluded) go last, faded; the rest keep the API order (spec OQ 3).
  const topics = [...scope.topics.filter((x) => x.stars !== 0), ...scope.topics.filter((x) => x.stars === 0)];
  const confirmed = scope.status === "confirmed";

  return (
    <main className="mx-auto max-w-2xl px-8 py-8">
      <h1 className="text-lg font-semibold">{t.title}</h1>
      <p className="mb-4 text-sm text-zinc-500">{t.subtitle(scope.prep_name, scope.days_left)}</p>

      {topics.length === 0 && <p className="text-sm text-zinc-500">{t.noTopics}</p>}
      {topics.some((x) => x.stars !== 0) && <p className="mb-2 text-xs text-zinc-500">{t.rateHint}</p>}
      <ol className="flex flex-col gap-2">
        {topics.map((topic) => {
          const isOpen = open.has(topic.id);
          const excluded = topic.stars === 0;
          return (
            <li
              key={topic.id}
              className={`rounded-xl border bg-white ${isOpen ? "border-indigo-400" : "border-zinc-200"} ${excluded ? "opacity-50" : ""}`}
            >
              <button
                type="button"
                data-topic-id={topic.id}
                aria-expanded={isOpen}
                onClick={() => toggle(topic.id)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left"
              >
                <span className="text-sm">
                  <span data-topic-name className="font-medium">{`${topic.order} · ${topic.name}`}</span>
                  <span className="ml-2 text-xs text-zinc-400">{`${topic.source_label} · ${topic.reason}`}</span>
                  {topic.origin === "user" && <Tag>{t.tagOutsideDocs}</Tag>}
                  {excluded && <Tag>{t.tagExcluded}</Tag>}
                </span>
                <ImportanceTag value={excluded ? null : topic.stars} />
              </button>
              {!excluded && (
                <div className="flex flex-col gap-1 px-4 pb-3">
                  <MasteryStarsInput
                    topicName={topic.name}
                    value={ratings[topic.id] ?? FIRST_STARS}
                    disabled={rating.has(topic.id)}
                    onPick={(n) => rate(topic.id, n)}
                  />
                  {rateError[topic.id] && (
                    <p role="alert" className="text-xs text-red-700">
                      {rateError[topic.id]}
                    </p>
                  )}
                </div>
              )}
              {isOpen && <TopicDetail id={topic.id} state={sources[topic.id]} onRetry={() => fetchSources(topic.id)} />}
            </li>
          );
        })}
      </ol>

      {scope.unmapped_questions.length > 0 && (
        <section
          role="region"
          aria-label={t.unmapped(scope.unmapped_questions.length)}
          className="mt-4 rounded-xl border border-dashed border-zinc-300 px-4 py-3"
        >
          <p className="font-mono text-xs text-zinc-400">{t.unmapped(scope.unmapped_questions.length)}</p>
          <ul>
            {scope.unmapped_questions.map((q) => (
              <QuestionItem key={q.id} q={q} />
            ))}
          </ul>
          <p className="mt-2 text-xs text-zinc-500">{t.unmappedHint}</p>
        </section>
      )}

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
            <button type="button" disabled className="rounded-lg border border-zinc-300 px-4 py-2 text-sm disabled:opacity-40">
              {t.edit}
            </button>
            <button
              type="button"
              disabled={confirming || topics.length === 0}
              onClick={confirm}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm text-white disabled:opacity-40"
            >
              {t.confirm}
            </button>
          </div>
          <p className="mt-1 text-xs text-zinc-400">{t.editSoon}</p>
          {confirmError && (
            <p role="alert" className="mt-1 text-xs text-red-700">
              {confirmError === "empty" ? t.scopeEmpty : t.confirmFailed}
            </p>
          )}
          <p className="mt-2 text-xs text-zinc-400">{t.hint}</p>
        </div>
      )}
    </main>
  );
}
