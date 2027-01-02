"use client";

import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { AnswerCanvasHandle } from "./AnswerCanvas";
import { Composer, type ComposerHandle } from "./Composer";
import { MessageList } from "./MessageList";
import type { OcrPreviewData, OcrStatus } from "./OcrConfirmCard";
import type { ProblemData } from "./ProblemCard";
import { roomStrings as t } from "./strings";
import { hasVerdictMark, type VerdictData } from "./VerdictMark";
import type { components } from "@/lib/api";
import type { SSEEvent } from "@/lib/sse";
import type { ChatMessage, ConfirmOcr, EndSession, MessageRole, RoomData, SendMessage, SendPayload, Transcribe } from "./types";

/** How close to the bottom (px) still counts as "following" the stream. A UI value, not a learning-model one. */
export const NEAR_BOTTOM_PX = 80;

// Without a transport the room behaves like S2: the message is shown, nobody answers.
const noReply: SendMessage & ConfirmOcr = async function* () {
  yield { event: "done", data: {} };
};

type Token = { speaker: "tutor" | "buddy"; text: string };
type SessionEndData = components["schemas"]["SessionEndEvent"];

/**
 * Tutor room (specs: chat-room-ui.md, chat-streaming.md).
 * Sends through `sendMessage` and turns the SSE reply into bubbles.
 */
/** The problem the canvas is answering now: the latest problem card (answer-canvas.md §2 B). */
function openProblemId(messages: ChatMessage[]): string | undefined {
  return messages.findLast((m) => m.problem)?.problem?.problem_id;
}

/** A confirm card takes its origin from the latest image the user sent (§2 E item 26). */
function imageOrigin(messages: ChatMessage[]): { source?: ChatMessage["image_source"]; problemId?: string } {
  const sent = messages.findLast((m) => m.role === "user" && m.input_mode === "image");
  return { source: sent?.image_source, problemId: sent?.image_problem_id };
}

const PURPOSES: readonly string[] = ["probe", "verify", "practice", "review"] satisfies ProblemData["purpose"][];

/**
 * A saved problem card's payload: the `problem` event's shape, with LaTeX to show
 * (problem-card-history.md §2.1 item 1 · an empty one would bring a canvas with no card, self-review PR #145).
 */
function isProblem(value: unknown): value is ProblemData {
  if (typeof value !== "object" || value === null) return false;
  const p = value as Record<string, unknown>;
  return (
    typeof p.problem_id === "string" &&
    typeof p.text_latex === "string" &&
    p.text_latex !== "" &&
    Number.isFinite(p.difficulty) &&
    typeof p.purpose === "string" &&
    PURPOSES.includes(p.purpose)
  );
}

/**
 * History messages as the room shows them: a saved `{problem}` card becomes a problem card, like one
 * from the stream; a broken one is dropped; any other card stays a progress card
 * (problem-card-history.md §2.1).
 */
function fromHistory(messages: ChatMessage[]): ChatMessage[] {
  return messages.flatMap((m) => {
    // A jsonb card may be anything; `in` on a non-object would throw (self-review PR #145).
    if (m.role !== "card" || typeof m.card !== "object" || m.card === null || !("problem" in m.card)) return [m];
    const problem = (m.card as { problem: unknown }).problem;
    return isProblem(problem) ? [{ ...m, card: null, problem }] : [];
  });
}

export function ChatRoom({
  room,
  sendMessage = noReply,
  confirmOcr = noReply,
  opening,
  imagesEnabled,
  transcribe,
  voiceEnabled,
  endSession,
  newSession,
  scopeHref,
  onInterrupted,
}: {
  room: RoomData;
  /** The prep's scope page; the header links to it only when given (scope-edit-entry.md §2.1). */
  scopeHref?: string;
  /** The room was left while a reply was streaming: what is on screen is cut off. Must be a stable function. */
  onInterrupted?: () => void;
  sendMessage?: SendMessage;
  /** POST /sessions/{id}/ocr/confirm (ocr-confirm-card.md). */
  confirmOcr?: ConfirmOcr;
  /** Rest of the POST /exam-preps/{id}/sessions stream: the opening message streams in with no user bubble (room-http.md §2). */
  opening?: AsyncIterable<SSEEvent>;
  imagesEnabled?: boolean;
  /** POST /sessions/{id}/transcribe; the mic shows only when given (voice-input.md). */
  transcribe?: Transcribe;
  voiceEnabled?: boolean;
  /** POST /sessions/{id}/end; the end button shows only when given (session-end-ui.md §2.1). */
  endSession?: EndSession;
  /** Where "ติวรอบใหม่" leads, and what opens the new session in place (§2.3). Without it the link reloads the page. */
  newSession?: { href: string; onOpen: () => void };
}) {
  const [messages, setMessages] = useState<ChatMessage[]>(() => fromHistory(room.messages));
  const [busy, setBusy] = useState(false);
  const [typing, setTyping] = useState(false);
  const [streamingId, setStreamingId] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  // ending: POST /end streams · ended: the session is over in this page (session-end-ui.md §2.2, §2.3).
  const [ending, setEnding] = useState(false);
  const [ended, setEnded] = useState(false);
  const newSessionLink = useRef<HTMLAnchorElement>(null);

  const nextId = useRef(0);
  // Messages made here sort after the history even when this device's clock is behind the server's:
  // the list is sorted by created_at, and the canvas follows the latest problem card (self-review PR #145).
  const lastTime = useRef(Math.max(0, ...room.messages.map((m) => Date.parse(m.created_at) || 0)));
  const abort = useRef<AbortController | null>(null);
  const log = useRef<HTMLElement>(null);
  const stick = useRef(true);
  const composer = useRef<ComposerHandle>(null);
  const canvas = useRef<AnswerCanvasHandle>(null);
  const busyRef = useRef(false);

  useEffect(() => () => abort.current?.abort(), []);
  useEffect(
    () => () => {
      if (busyRef.current) onInterrupted?.();
    },
    [onInterrupted],
  );
  // The pressed button is disabled now: focus goes to the way on (§2.5 item 3).
  useEffect(() => {
    if (ended) newSessionLink.current?.focus();
  }, [ended]);
  // Object URLs of photos sent in this session (thumbnails · answer-canvas.md §2 D item 24).
  const previewUrls = useRef<string[]>([]);
  useEffect(() => () => previewUrls.current.forEach((url) => URL.revokeObjectURL(url)), []);

  // Follow the stream only when the user is already near the bottom (chat-streaming.md §2).
  useLayoutEffect(() => {
    const el = log.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [messages, typing]);

  function onScroll() {
    const el = log.current;
    if (el) stick.current = el.scrollHeight - el.clientHeight - el.scrollTop <= NEAR_BOTTOM_PX;
  }

  function nextTime(): string {
    lastTime.current = Math.max(Date.now(), lastTime.current + 1);
    return new Date(lastTime.current).toISOString();
  }

  function newMessage(role: MessageRole, content: string | null, extra: Partial<ChatMessage> = {}): ChatMessage {
    return {
      id: `local-${nextId.current++}`,
      role,
      content,
      input_mode: null,
      attachment_path: null,
      created_at: nextTime(),
      ...extra,
    };
  }

  function append(message: ChatMessage) {
    setMessages((prev) => [...prev, message]);
  }

  function setOcrStatus(id: string, status: OcrStatus) {
    setMessages((prev) => prev.map((m) => (m.id === id && m.ocr ? { ...m, ocr: { ...m.ocr, status } } : m)));
  }

  function appendText(id: string, text: string) {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, content: (m.content ?? "") + text } : m)));
  }

  async function send(payload: SendPayload) {
    const { text, image } = payload;
    let preview_url: string | undefined;
    if (image) {
      preview_url = URL.createObjectURL(image);
      previewUrls.current.push(preview_url);
    }
    append(
      newMessage("user", text, {
        input_mode: image ? "image" : payload.voice ? "voice" : "text",
        // Not uploaded yet, so no Storage path (chat-room-ui.md AC-6c).
        attachment_name: image ? image.name : null,
        ...(preview_url && { preview_url }),
        ...(image && { image_source: payload.source ?? "photo", image_problem_id: openProblemId(messages) }),
      }),
    );
    stick.current = true;
    const controller = new AbortController();
    abort.current = controller;
    await play(sendMessage(payload, controller.signal), controller.signal);
  }

  /** Sends the confirmed lines; the card locks only when the check reply finishes (ocr-confirm-card.md §2). */
  async function confirm(id: string, lines: string[]) {
    if (busyRef.current) return;
    setOcrStatus(id, "sending");
    const controller = new AbortController();
    abort.current = controller;
    const done = await play(confirmOcr(lines, controller.signal), controller.signal);
    if (!controller.signal.aborted) setOcrStatus(id, done ? "confirmed" : "pending");
  }

  function retake(id: string) {
    setOcrStatus(id, "retaken");
    // An answer drawn on the canvas goes back to the canvas; a photo, or no canvas any more, opens the picker (§2 E).
    // Only to the canvas of the same problem: a newer problem's canvas is empty (self-review PR #124).
    const ocr = messages.find((m) => m.id === id)?.ocr;
    const sameProblem = ocr?.problemId !== undefined && ocr.problemId === openProblemId(messages);
    if (ocr?.source === "canvas" && sameProblem && canvas.current?.goTo()) return;
    composer.current?.pickPhoto();
  }

  /** Ends the session: summary bubble, then the room locks (session-end-ui.md §2.2–§2.4). */
  async function end() {
    if (!endSession || busyRef.current || ended) return;
    setEnding(true);
    const controller = new AbortController();
    abort.current = controller;
    // 409 before the stream: the session was already ended elsewhere, so end here too without a summary (§2.4 item 1).
    async function* events(): AsyncGenerator<SSEEvent> {
      try {
        yield* endSession!(controller.signal);
      } catch (e) {
        if ((e as { status?: number }).status !== 409) throw e;
        yield { event: "done", data: {} };
      }
    }
    const done = await play(events(), controller.signal);
    if (controller.signal.aborted) return;
    setEnding(false);
    if (done) setEnded(true);
  }

  /** Shows one SSE reply as bubbles (chat-streaming.md §2). Resolves true when it ended with `done`. */
  async function play(events: AsyncIterable<SSEEvent>, signal: AbortSignal): Promise<boolean> {
    busyRef.current = true;
    setFailed(false);
    setBusy(true);
    setTyping(true);

    // The bubble that tokens of the same speaker are appended to, in this stream only.
    let current = null as { id: string; speaker: Token["speaker"] } | null;
    let done = false;
    try {
      for await (const { event, data } of events) {
        if (signal.aborted) return false;
        if (event === "token") {
          const { speaker, text } = data as Token;
          if (current?.speaker === speaker) {
            appendText(current.id, text);
          } else {
            const message = newMessage(speaker, text);
            append(message);
            current = { id: message.id, speaker };
            setStreamingId(message.id);
          }
          setTyping(false);
        } else if (event === "buddy") {
          append(newMessage("buddy", (data as { text: string }).text));
          current = null;
          setStreamingId(null);
          setTyping(false);
        } else if (event === "problem") {
          // Shown as a problem card; the tutor's next tokens start a new bubble (problem-card.md AC-6).
          append(newMessage("card", null, { problem: data as ProblemData }));
          current = null;
          setStreamingId(null);
        } else if (event === "ocr_preview") {
          // Only one card waits at a time: a newer photo replaces older unconfirmed ones (AC-20).
          const preview = data as OcrPreviewData;
          if (preview.lines.length > 0) {
            setMessages((prev) => [
              ...prev.map((m) => (m.ocr?.status === "pending" || m.ocr?.status === "arriving" ? { ...m, ocr: { ...m.ocr, status: "retaken" as const } } : m)),
              newMessage("card", null, { ocr: { preview, status: "arriving", ...imageOrigin(prev) } }),
            ]);
          }
          current = null;
          setStreamingId(null);
        } else if (event === "verdict") {
          // Shown above the tutor's words; a verdict with no mark leaves the bubble whole (verdict-mark.md AC-3, AC-4).
          const verdict = data as VerdictData;
          if (hasVerdictMark(verdict)) {
            append(newMessage("card", null, { verdict }));
            current = null;
            setStreamingId(null);
          }
        } else if (event === "progress_card") {
          // Shown as a card; the tutor's next tokens start a new bubble (progress-card.md AC-9).
          append(newMessage("card", null, { card: data as ChatMessage["card"] }));
          current = null;
          setStreamingId(null);
        } else if (event === "session_end") {
          // The summary is one tutor bubble, a line per line (PM-05 · session-end-ui.md §2.2 item 3).
          const { summary_lines } = data as SessionEndData;
          append(newMessage("tutor", summary_lines.join("\n")));
          current = null;
          setStreamingId(null);
          setTyping(false);
        } else if (event === "done") {
          done = true;
          break;
        } else if (event === "error") {
          break;
        }
        // Other events (scope_patch, ...) are separate features.
      }
    } catch {
      // A network failure is shown like an error event.
    }
    setMessages((prev) =>
      prev.map((m) => (m.ocr?.status === "arriving" ? { ...m, ocr: { ...m.ocr, status: "pending" } } : m)),
    );
    if (signal.aborted) return false;
    busyRef.current = false;
    setBusy(false);
    setTyping(false);
    setStreamingId(null);
    setFailed(!done);
    return done;
  }

  // The opening stream can be read only once; the ref keeps a second effect run
  // (React Strict Mode) from reading it again. Its owner aborts it on unmount.
  const openingStarted = useRef(false);
  useEffect(() => {
    if (!opening || openingStarted.current) return;
    openingStarted.current = true;
    void play(opening, new AbortController().signal);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- play once per opening stream
  }, [opening]);

  return (
    <div className="flex h-screen flex-col px-8 pb-5">
      <header className="mx-auto flex w-full max-w-2xl items-center justify-between py-4 text-xs text-zinc-400">
        <span>
          <b className="font-medium text-zinc-600">{room.prep_name}</b> · <span>{t.daysLeft(room.days_left)}</span>
        </span>
        <span className="flex items-center gap-4">
          {endSession && (
            <button type="button" onClick={() => void end()} disabled={busy || ended} className="hover:text-zinc-600 disabled:opacity-40">
              {t.endSession}
            </button>
          )}
          {scopeHref && (
            <Link href={scopeHref} className="hover:text-zinc-600">
              {t.scope}
            </Link>
          )}
          <Link href="/" className="hover:text-zinc-600">
            {t.exitRoom}
          </Link>
        </span>
      </header>
      <main ref={log} role="log" onScroll={onScroll} className="-mx-8 flex-1 overflow-y-auto px-8">
        <div className="mx-auto w-full max-w-2xl pb-3">
          <MessageList
            messages={messages}
            tutorName={room.tutor_name}
            buddyName={room.buddy_name}
            userName={room.user_name}
            streamingId={streamingId}
            typing={typing}
            onOcrConfirm={confirm}
            onOcrRetake={retake}
            ocrDisabled={ending || ended}
            // Gone after the end, so the summary stays the last thing in the chat (session-end-ui.md §2.3 · AC-1, AC-4).
            answerCanvas={ended ? undefined : { onSend: send, disabled: busy, maxImageMb: room.limits.max_image_mb, handle: canvas }}
          />
        </div>
      </main>
      <div className="bg-white pt-3">
        {ended && (
          <p role="status" className="mx-auto mb-2 flex w-full max-w-2xl flex-wrap items-center gap-x-4 gap-y-1 pl-4 text-xs text-zinc-500">
            <span>{t.sessionEnded}</span>
            <Link href="/" className="text-zinc-700 underline hover:text-zinc-900">
              {t.backHome}
            </Link>
            <a
              ref={newSessionLink}
              // No href from the room page: "?" is this page, so the link reloads the room (§2.3 item 2).
              // ("" would do the same, but React drops an empty href and the link would lose its role.)
              href={newSession?.href ?? "?"}
              onClick={(e) => {
                // A modified click (new tab, new window) keeps the browser's own behaviour (self-review PR #143).
                if (!newSession || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return;
                e.preventDefault();
                newSession.onOpen();
              }}
              className="text-zinc-700 underline hover:text-zinc-900"
            >
              {t.newSession}
            </a>
          </p>
        )}
        {failed && (
          <p role="alert" className="mx-auto mb-2 w-full max-w-2xl pl-4 text-xs text-red-700">
            {t.sendFailed}
          </p>
        )}
        <Composer
          limits={room.limits}
          onSend={send}
          disabled={busy}
          locked={ending || ended}
          imagesEnabled={imagesEnabled}
          handle={composer}
          transcribe={transcribe}
          voiceEnabled={voiceEnabled}
        />
      </div>
    </div>
  );
}
