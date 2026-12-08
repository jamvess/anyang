"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import type { components } from "@/lib/api";
import { MessageText } from "@/components/chat/MessageText";
import { apiSSE } from "@/lib/auth";
import { scopeStrings as t } from "./strings";

// Spec: specs/features/scope/scope-chat-web.md §2.1–§2.4 (S13 · SM-06). The chat panel only sends and
// shows; each scope_patch goes to the page through `onPatch` (§2.3). No history: a new visit starts empty.

export type ScopePatch = components["schemas"]["ScopePatchEvent"];

type Message = { id: number; speaker: "user" | "tutor"; text: string };
type Alert = null | "tooLong" | "rateLimited" | "sendFailed" | "notReady";

const ALERT_TEXT: Record<Exclude<Alert, null>, string> = {
  tooLong: t.tooLong,
  rateLimited: t.rateLimited,
  sendFailed: t.sendFailed,
  notReady: t.chatNotReady,
};

/** A refused request before the stream starts → what the page says (§2.4). The status is enough:
 * 422 is also `validation_error`, but the page never sends a body that fails validation (the send
 * button needs text), so a 422 here is `message_too_long`. */
function alertOf(status: number | undefined): Alert | "notFound" | "login" {
  if (status === 401) return "login";
  if (status === 404) return "notFound";
  if (status === 409) return "notReady";
  if (status === 422) return "tooLong";
  if (status === 429) return "rateLimited";
  return "sendFailed";
}

type Props = {
  prepId: string;
  /** Called for each scope_patch as it arrives (SM-07). */
  onPatch: (patch: ScopePatch) => void;
  /** Called when a stream ends, however it ended (done, error, cut off). */
  onStreamEnd: () => void;
  /** True while a reply streams: the page locks “แก้เสร็จแล้ว”. */
  onBusy: (busy: boolean) => void;
  onNotFound: () => void;
  /** “โหลดใหม่” of 409 scope_not_ready; true when the scope loaded. */
  onReload: () => Promise<boolean>;
};

export function ScopeChat({ prepId, onPatch, onStreamEnd, onBusy, onNotFound, onReload }: Props) {
  const [messages, setMessages] = useState<Message[]>([{ id: 0, speaker: "tutor", text: t.greeting }]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [alert, setAlert] = useState<Alert>(null);
  const nextId = useRef(1);
  const sending = useRef(false);

  const canSend = !busy && text.trim() !== "";

  function setBusyBoth(on: boolean) {
    sending.current = on;
    setBusy(on);
    onBusy(on);
  }

  async function send() {
    if (sending.current || text.trim() === "") return;
    const sent = text;
    const userId = nextId.current++;
    setBusyBoth(true);
    setWaiting(true);
    setAlert(null);
    setText("");
    setMessages((prev) => [...prev, { id: userId, speaker: "user", text: sent }]);

    let tutorId: number | null = null;
    let started = false;
    let finished = false;
    let failed = false;
    const addTutor = (piece: string) => {
      setWaiting(false);
      if (tutorId === null) {
        const id = nextId.current++;
        tutorId = id;
        setMessages((prev) => [...prev, { id, speaker: "tutor", text: piece }]);
      } else {
        const id = tutorId;
        setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, text: m.text + piece } : m)));
      }
    };

    try {
      for await (const ev of apiSSE(`/exam-preps/${prepId}/scope/chat`, { text: sent })) {
        started = true;
        if (ev.event === "scope_patch") onPatch(ev.data as ScopePatch);
        else if (ev.event === "token") {
          // After an error the reply is over: later text is not glued to it (second self-review).
          if (!failed) addTutor(String((ev.data as { text?: unknown }).text ?? ""));
        } else if (ev.event === "error") {
          // Patches that came stay: the API saved them before the reply (§2.4).
          if (tutorId === null) addTutor(t.aiDown);
          failed = true;
        } else if (ev.event === "done") {
          finished = true;
          break;
        }
      }
    } catch (e) {
      if (!started) {
        const kind = alertOf((e as { status?: number }).status);
        // 401: the page is leaving for login; the button stays locked so nothing is sent twice (self-review).
        if (kind === "login") return;
        // Refused before the stream: the message was not taken, so it goes back to the box,
        // unless the user typed something new meanwhile (self-review).
        setMessages((prev) => prev.filter((m) => m.id !== userId));
        setText((cur) => (cur.trim() === "" ? sent : cur));
        if (kind === "notFound") onNotFound();
        else setAlert(kind);
        finished = true;
      }
    }
    // Cut off before done: what came stays; with no reply at all the tutor says so (§2.4 · self-review).
    if (!finished && tutorId === null) addTutor(t.aiDown);
    setWaiting(false);
    setBusyBoth(false);
    onStreamEnd();
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      if (canSend) void send();
    }
  }

  return (
    <section className="flex min-h-80 flex-col rounded-xl border border-zinc-200 bg-white">
      <div role="log" aria-label={t.chatLog} className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
        {messages.map((m) => (
          <div key={m.id} className={m.speaker === "user" ? "self-end text-right" : ""}>
            <p className="text-[11px] text-zinc-400">{m.speaker === "user" ? t.you : t.tutor}</p>
            <div
              data-speaker={m.speaker}
              className={`inline-block max-w-prose rounded-2xl px-3 py-2 text-sm ${m.speaker === "user" ? "bg-zinc-900 text-white" : "bg-zinc-100"}`}
            >
              {m.speaker === "tutor" ? <MessageText content={m.text} /> : m.text}
            </div>
          </div>
        ))}
        {waiting && <p className="text-xs text-zinc-400">{t.thinking}</p>}
      </div>
      {alert && (
        <div role="alert" className="mx-4 mb-2 text-xs text-red-700">
          {ALERT_TEXT[alert]}{" "}
          {alert === "notReady" && (
            <button
              type="button"
              onClick={() => void onReload().then((ok) => ok && setAlert(null))}
              className="underline"
            >
              {t.reload}
            </button>
          )}
        </div>
      )}
      <div className="flex items-end gap-2 border-t border-zinc-200 p-3">
        <textarea
          aria-label={t.input}
          placeholder={t.input}
          value={text}
          rows={2}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          className="min-w-0 flex-1 resize-none rounded-lg border border-zinc-300 px-3 py-2 text-sm"
        />
        <button
          type="button"
          disabled={!canSend}
          onClick={() => void send()}
          className="rounded-lg bg-zinc-900 px-4 py-2 text-sm text-white disabled:opacity-40"
        >
          {t.send}
        </button>
      </div>
    </section>
  );
}
