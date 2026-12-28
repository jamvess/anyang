import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ChatRoom } from "@/components/chat/ChatRoom";
import { TutorRoom } from "@/components/chat/TutorRoom";
import type { RoomData } from "@/components/chat/types";
import fixture from "../fixtures/room/session-s15.json";

// Spec: specs/features/scope/scope-edit-entry.md §2.1 · AC-1 to AC-4. Every request goes to a mocked fetch.

const API = "http://api.test";
const PREP = "11111111-1111-4111-8111-111111111111";
const SESSION = "22222222-2222-4222-8222-222222222222";
const SCOPE_PAGE = `/preps/${PREP}/scope`;

const LINK = "ขอบเขต";
const EXIT = "ออกจากห้องติว";
const END = "จบการติว";
const ENDED = "จบการติวรอบนี้แล้ว";
const TYPING = "กำลังพิมพ์";

const sse = (name: string) => readFileSync(join(__dirname, "..", "fixtures", "sse", name), "utf8");
const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const sseResponse = (body: BodyInit) =>
  new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });

/** The room of PREP with an open session; `routes` adds the POSTs a test needs. */
async function openRoom(routes: Record<string, () => Response> = {}) {
  const all: Record<string, () => Response> = {
    [`GET /exam-preps/${PREP}/sessions/active`]: () => json({ session_id: SESSION }),
    [`GET /sessions/${SESSION}`]: () => json({ ...fixture, session_id: SESSION, messages: [] }),
    ...routes,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
      const key = `${(init.method ?? "GET").toUpperCase()} ${String(input).replace(API, "")}`;
      if (!all[key]) throw new Error(`unexpected request ${key}`);
      return all[key]();
    }),
  );
  const utils = render(<TutorRoom prepId={PREP} />);
  await waitFor(() => expect(utils.getByRole("button", { name: END })).toBeTruthy());
  const href = (name: string) => utils.getByRole("link", { name }).getAttribute("href");
  return { ...utils, href };
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("Tutor room · link to the scope page", () => {
  it("SM10 the room header links to the prep's scope page, next to the exit link (AC-1)", async () => {
    const u = await openRoom();

    expect(u.href(LINK)).toBe(SCOPE_PAGE);
    expect(u.href(EXIT)).toBe("/");
    // Order on screen: จบการติว · ขอบเขต · ออกจากห้องติว (§2.1 item 1).
    const header = u.getByRole("link", { name: EXIT }).closest("header")!;
    expect([...header.querySelectorAll("button, a")].map((e) => e.textContent)).toEqual([END, LINK, EXIT]);
  });

  it("SM10 the link stays while the tutor is answering (AC-2)", async () => {
    // A reply that never ends: the tutor keeps typing.
    const u = await openRoom({ [`POST /sessions/${SESSION}/messages`]: () => sseResponse(new ReadableStream()) });
    fireEvent.change(u.getByRole("textbox", { name: "พิมพ์ตอบ" }), { target: { value: "เรื่องนี้ออกไหม" } });
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "ส่ง" })));

    expect(await u.findByLabelText(TYPING)).toBeTruthy();
    expect(u.href(LINK)).toBe(SCOPE_PAGE);
  });

  it("SM10 the link stays after the session has ended (AC-2)", async () => {
    const u = await openRoom({ [`POST /sessions/${SESSION}/end`]: () => sseResponse(sse("session_end.txt")) });
    await act(async () => void fireEvent.click(u.getByRole("button", { name: END })));

    await waitFor(() => expect(u.getByText(ENDED)).toBeTruthy());
    expect(u.href(LINK)).toBe(SCOPE_PAGE);
  });

  it("TM06 the link adds no button to the room (AC-3)", async () => {
    const u = await openRoom();

    expect(u.getByRole("link", { name: LINK })).toBeTruthy();
    const names = u.getAllByRole("button").map((b) => b.getAttribute("aria-label") ?? b.textContent);
    expect([...new Set(names)].sort()).toEqual(["ส่ง", "แนบรูป", END].sort());
  });

  it("SM10 a room without scopeHref has no scope link (AC-4)", () => {
    const u = render(<ChatRoom room={{ ...(fixture as RoomData), messages: [] }} />);

    expect(u.getByRole("link", { name: EXIT })).toBeTruthy();
    expect(u.queryByRole("link", { name: LINK })).toBeNull();
  });
});
