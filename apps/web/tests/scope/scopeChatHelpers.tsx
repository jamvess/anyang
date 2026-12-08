import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act } from "@testing-library/react";
import { vi } from "vitest";

// Shared by the tests of specs/features/scope/scope-chat-web.md (S13 chat edit, S14 change log).
// Every request goes to a mocked fetch routed by "METHOD path".

export const API = "http://api.test";
export const PREP = "11111111-1111-4111-8111-111111111111";
export const SCOPE = `GET /exam-preps/${PREP}/scope`;
export const CHAT = `POST /exam-preps/${PREP}/scope/chat`;
export const CHANGES = `GET /exam-preps/${PREP}/scope/changes`;
export const CONFIRM = `POST /exam-preps/${PREP}/scope/confirm`;
export const ROOM = `/preps/${PREP}/room`;

/** The page's words (spec §2), in one place so a wording change touches one line. */
export const W = {
  edit: "ขอแก้ก่อน",
  editSoon: "แก้ผ่านแชทได้เร็วๆ นี้",
  confirm: "ยืนยันขอบเขตนี้",
  liveTitle: "ขอบเขต · อัปเดตสด",
  greeting: "อยากแก้อะไรบอกมาได้เลย",
  input: "บอกติวเตอร์ว่าอยากแก้อะไร",
  send: "ส่ง",
  finish: "แก้เสร็จแล้ว",
  thinking: "กำลังคิด…",
  tooLong: "ข้อความยาวไป ขอสั้นลงหน่อยนะ",
  rateLimited: "ส่งถี่ไป รอสักครู่แล้วลองใหม่นะ",
  sendFailed: "ส่งไม่สำเร็จ ลองอีกครั้งนะ",
  notReady: "ขอบเขตยังไม่พร้อม",
  reload: "โหลดใหม่",
  aiDown: "ตอบไม่ได้ตอนนี้ ลองพิมพ์อีกครั้งนะ",
  justNow: "เมื่อสักครู่",
} as const;

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
export const apiError = (status: number, code: string) => () => json({ error: { code, message: "x" } }, status);

export const sseText = (name: string) => readFileSync(join(__dirname, "..", "fixtures", "sse", name), "utf8");
export const sseResponse = (text: string) =>
  new Response(text, { status: 200, headers: { "Content-Type": "text/event-stream" } });

/** One SSE event as text. */
export const ev = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
export const patch = (topic_id: string, changes: Record<string, unknown>) => ev("scope_patch", { topic_id, changes });
export const token = (text: string) => ev("token", { speaker: "tutor", text });
export const done = ev("done", {});

/** An SSE response the test writes to chunk by chunk; `close()` ends it without anything more. */
export function openStream() {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  const encoder = new TextEncoder();
  return {
    response: new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } }),
    push: (text: string) => act(async () => controller.enqueue(encoder.encode(text))),
    close: () => act(async () => controller.close()),
  };
}

export type Handler = (init: RequestInit) => Response | Promise<Response>;
export type Call = { key: string; init: RequestInit };

/** fetch mock routed by "METHOD path"; a list is used one response per call. */
export function mockApi(routes: Record<string, Handler | Handler[]>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
      const key = `${(init.method ?? "GET").toUpperCase()} ${String(input).replace(API, "")}`;
      calls.push({ key, init });
      const route = routes[key];
      if (!route) throw new Error(`unexpected request ${key}`);
      const handler = Array.isArray(route) ? route.shift() : route;
      if (!handler) throw new Error(`no more responses for ${key}`);
      return handler(init);
    }),
  );
  return {
    calls,
    count: (key: string) => calls.filter((c) => c.key === key).length,
    bodies: (key: string) => calls.filter((c) => c.key === key).map((c) => JSON.parse(String(c.init.body))),
  };
}

/** Let the promises of a finished request settle. */
export const settle = () => act(async () => new Promise((r) => setTimeout(r, 0)));

/** Topic rows (the toggle buttons) in screen order, and one row's list item. */
export const rows = (el: HTMLElement) => [...el.querySelectorAll<HTMLElement>("[data-topic-id]")];
export const rowIds = (el: HTMLElement) => rows(el).map((r) => r.getAttribute("data-topic-id"));
export const item = (el: HTMLElement, id: string) =>
  el.querySelector<HTMLElement>(`[data-topic-id="${id}"]`)!.closest("li")!;
export const tagOf = (el: HTMLElement, id: string) => item(el, id).querySelector<HTMLElement>("[data-importance]");
/** The "{before} → {after} · เมื่อสักครู่" line of a row (spec §2.3 item 5), or null. */
export const changeLine = (el: HTMLElement, id: string) => item(el, id).querySelector<HTMLElement>("[data-change]");
/** Chat messages in order: [speaker, text]. */
export const messages = (el: HTMLElement) =>
  [...el.querySelectorAll<HTMLElement>("[data-speaker]")].map((m) => [m.getAttribute("data-speaker"), m.textContent?.trim()]);
