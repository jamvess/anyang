import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Activity } from "react";
import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ChatRoom } from "@/components/chat/ChatRoom";
import { TutorRoom } from "@/components/chat/TutorRoom";
import type { RoomData } from "@/components/chat/types";
import fixture from "../fixtures/room/session-s15.json";

// Spec: specs/features/scope/scope-edit-entry.md §2.1 · AC-1 to AC-4, AC-14 to AC-16. Every request goes to a mocked fetch.

const API = "http://api.test";
const PREP = "11111111-1111-4111-8111-111111111111";
const SESSION = "22222222-2222-4222-8222-222222222222";
// Session id inside room_session_start.txt (copied from the API stub).
const NEW_SESSION = "5f0c2a8e-3b1d-4c6e-9a7f-2d8b1e4c6a90";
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

describe("Tutor room · back from the scope page", () => {
  // Next hides the room it leaves (React <Activity>) and keeps its state; coming back opens the room again.
  const saved = (content: string) => ({ ...fixture.messages[0], id: "saved-1", role: "tutor", content, card: null });
  const roomOf = (id: string, messages: unknown[] = []) => json({ ...fixture, session_id: id, messages });
  const noSession = () =>
    new Response(JSON.stringify({ error: { code: "no_active_session", message: "x" } }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });

  /** A reply that never ends by itself and breaks when the request is aborted, as a real fetch does. */
  const hanging = (init: RequestInit) =>
    sseResponse(
      new ReadableStream({
        start: (c) => init.signal?.addEventListener("abort", () => c.error(new DOMException("aborted", "AbortError"))),
      }),
    );

  async function openIn(routes: Record<string, (init: RequestInit) => Response>) {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
        const key = `${(init.method ?? "GET").toUpperCase()} ${String(input).replace(API, "")}`;
        if (!routes[key]) throw new Error(`unexpected request ${key}`);
        return routes[key](init);
      }),
    );
    const page = (mode: "visible" | "hidden") => (
      <Activity mode={mode}>
        <TutorRoom prepId={PREP} />
      </Activity>
    );
    const u = render(page("visible"));
    await waitFor(() => expect(u.getByRole("button", { name: END })).toBeTruthy());
    const leaveAndReturn = async () => {
      await act(async () => u.rerender(page("hidden")));
      await act(async () => u.rerender(page("visible")));
    };
    const input = () => u.getByRole("textbox", { name: "พิมพ์ตอบ" }) as HTMLTextAreaElement;
    const end = () => u.getByRole("button", { name: END }) as HTMLButtonElement;
    return { ...u, leaveAndReturn, input, end };
  }

  const ACTIVE = `GET /exam-preps/${PREP}/sessions/active`;

  it("SM10 leaving while the tutor answers: the room is usable again and shows the saved reply (AC-14)", async () => {
    let sent = false;
    const u = await openIn({
      [ACTIVE]: () => json({ session_id: SESSION }),
      [`GET /sessions/${SESSION}`]: () => roomOf(SESSION, sent ? [saved("คำตอบที่บันทึกไว้แล้ว")] : []),
      [`POST /sessions/${SESSION}/messages`]: (init) => ((sent = true), hanging(init)),
    });
    fireEvent.change(u.input(), { target: { value: "เรื่องนี้ออกไหม" } });
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "ส่ง" })));
    expect(u.end().disabled).toBe(true);

    await u.leaveAndReturn();

    expect(await u.findByText("คำตอบที่บันทึกไว้แล้ว")).toBeTruthy();
    expect(u.queryByLabelText(TYPING)).toBeNull();
    expect(u.queryByRole("alert")).toBeNull();
    expect(u.end().disabled).toBe(false);
    fireEvent.change(u.input(), { target: { value: "ต่อเลย" } });
    expect(u.getByRole("button", { name: "ส่ง" })).toHaveProperty("disabled", false);
  });

  it("SM10 leaving after the session ended: coming back opens the new session, not the locked one (AC-15)", async () => {
    let ended = false;
    const u = await openIn({
      [ACTIVE]: () => (ended ? noSession() : json({ session_id: SESSION })),
      [`GET /sessions/${SESSION}`]: () => roomOf(SESSION),
      [`POST /sessions/${SESSION}/end`]: () => ((ended = true), sseResponse(sse("session_end.txt"))),
      [`POST /exam-preps/${PREP}/sessions`]: () => sseResponse(sse("room_session_start.txt")),
      [`GET /sessions/${NEW_SESSION}`]: () => roomOf(NEW_SESSION),
    });
    await act(async () => void fireEvent.click(u.end()));
    await waitFor(() => expect(u.getByText(ENDED)).toBeTruthy());

    await u.leaveAndReturn();

    await waitFor(() => expect(u.queryByText(ENDED)).toBeNull());
    await waitFor(() => expect(u.end().disabled).toBe(false));
    expect(u.input().disabled).toBe(false);
    // The opening of the new session is played.
    expect(u.container.querySelector('[data-role="tutor"]')).toBeTruthy();
  });

  it("SM10 leaving an idle room keeps what was typed (AC-16)", async () => {
    const u = await openIn({
      [ACTIVE]: () => json({ session_id: SESSION }),
      [`GET /sessions/${SESSION}`]: () => roomOf(SESSION),
    });
    fireEvent.change(u.input(), { target: { value: "พิมพ์ค้างไว้" } });

    await u.leaveAndReturn();

    await act(async () => new Promise((r) => setTimeout(r, 0)));
    expect(u.input().value).toBe("พิมพ์ค้างไว้");
  });
});
