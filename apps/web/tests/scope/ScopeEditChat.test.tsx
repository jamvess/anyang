import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScopeReview } from "@/components/scope/ScopeReview";
import { loginRedirect } from "@/lib/auth";
import scopeFixture from "../fixtures/scope/scope-s12.json";
import {
  API,
  CHAT,
  PREP,
  SCOPE,
  W,
  apiError,
  done,
  json,
  messages,
  mockApi,
  openStream,
  patch,
  settle,
  sseResponse,
  sseText,
  tagOf,
  token,
  type Handler,
} from "./scopeChatHelpers";

// Spec: specs/features/scope/scope-chat-web.md §2.1, §2.2, §2.4 · AC-1 to AC-8, AC-16 to AC-22.
// S13 is a mode of the scope page (§10 item 1). The chat stream is the stub's (fixtures/sse/scope_chat.txt).

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-8" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const draft = () => json(scopeFixture);

async function open(routes: Record<string, Handler | Handler[]> = {}, props: { startEditing?: boolean } = {}) {
  const api = mockApi({ [SCOPE]: draft, ...routes });
  const navigate = vi.fn();
  const utils = render(<ScopeReview prepId={PREP} navigate={navigate} {...props} />);
  await waitFor(() => expect(utils.queryByText("กำลังโหลดขอบเขต…")).toBeNull());
  return { ...utils, api, navigate };
}

/** Opens S12 and presses ขอแก้ก่อน. */
async function openEdit(routes: Record<string, Handler | Handler[]> = {}) {
  const utils = await open(routes);
  await act(async () => void fireEvent.click(utils.getByRole("button", { name: W.edit })));
  return utils;
}

type Utils = Awaited<ReturnType<typeof openEdit>>;
const box = (u: Utils) => u.getByRole("textbox", { name: W.input }) as HTMLTextAreaElement;
const sendBtn = (u: Utils) => u.getByRole("button", { name: W.send }) as HTMLButtonElement;
const finishBtn = (u: Utils) => u.getByRole("button", { name: W.finish }) as HTMLButtonElement;

async function type(u: Utils, text: string) {
  await act(async () => void fireEvent.change(box(u), { target: { value: text } }));
}
async function send(u: Utils, text: string) {
  await type(u, text);
  await act(async () => void fireEvent.click(sendBtn(u)));
  await settle();
}

let toLogin: ReturnType<typeof vi.fn<(href: string) => void>>;

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  toLogin = vi.fn<(href: string) => void>();
  vi.spyOn(loginRedirect, "go").mockImplementation(toLogin);
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("S12 → S13", () => {
  // AC-1
  it("SM06 ขอแก้ก่อน can be pressed on a draft scope, without the coming-soon line", async () => {
    const u = await open();

    expect((u.getByRole("button", { name: W.edit }) as HTMLButtonElement).disabled).toBe(false);
    expect(u.queryByText(W.editSoon)).toBeNull();
  });

  // AC-2
  it("SM06 ขอแก้ก่อน opens the live chat beside the list, with no request to the chat", async () => {
    const u = await openEdit();

    expect(u.getByText(W.liveTitle)).toBeTruthy();
    expect(messages(u.container)).toEqual([["tutor", W.greeting]]);
    expect(box(u)).toBeTruthy();
    expect(finishBtn(u).disabled).toBe(false);
    expect(u.queryByRole("button", { name: W.confirm })).toBeNull();
    expect(u.queryByRole("button", { name: W.edit })).toBeNull();
    // the topic list stays
    expect(u.container.querySelector('[data-topic-id="t7"]')).toBeTruthy();
    expect(u.api.count(CHAT)).toBe(0);
  });

  // AC-3
  it("SM06 a confirmed scope has no ขอแก้ก่อน", async () => {
    const u = await open({ [SCOPE]: () => json({ ...scopeFixture, status: "confirmed" }) });

    expect(u.queryByRole("button", { name: W.edit })).toBeNull();
  });

  // AC-4
  it("SM06 startEditing opens a draft scope straight in the chat", async () => {
    const u = await open({}, { startEditing: true });

    expect(u.getByText(W.liveTitle)).toBeTruthy();
    expect(u.getByRole("textbox", { name: W.input })).toBeTruthy();
  });

  it("SM06 startEditing on a confirmed scope shows the read-only S12", async () => {
    const u = await open({ [SCOPE]: () => json({ ...scopeFixture, status: "confirmed" }) }, { startEditing: true });

    expect(u.queryByText(W.liveTitle)).toBeNull();
    expect(u.queryByRole("textbox", { name: W.input })).toBeNull();
    expect(u.getByText("ยืนยันขอบเขตแล้ว")).toBeTruthy();
  });
});

describe("S13 sending", () => {
  // AC-5
  it("SM06 sends the text with the token, shows it in the chat and clears the box", async () => {
    const u = await openEdit({ [CHAT]: () => sseResponse(sseText("scope_chat.txt")) });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");

    expect(u.api.bodies(CHAT)).toEqual([{ text: "การจัดกลุ่มอาจารย์เน้นมาก" }]);
    const call = u.api.calls.find((c) => c.key === CHAT)!;
    expect(new Headers(call.init.headers).get("Authorization")).toBe("Bearer t-8");
    expect(messages(u.container)[1]).toEqual(["user", "การจัดกลุ่มอาจารย์เน้นมาก"]);
    expect(box(u).value).toBe("");
  });

  // AC-6
  it("SM06 Enter sends, Shift+Enter does not", async () => {
    const u = await openEdit({ [CHAT]: () => sseResponse(sseText("scope_chat.txt")) });

    await type(u, "กำลังสามไม่ต้องเรียน");
    await act(async () => void fireEvent.keyDown(box(u), { key: "Enter", shiftKey: true }));
    expect(u.api.count(CHAT)).toBe(0);

    await act(async () => void fireEvent.keyDown(box(u), { key: "Enter" }));
    await settle();
    expect(u.api.bodies(CHAT)).toEqual([{ text: "กำลังสามไม่ต้องเรียน" }]);
  });

  it.each([[""], ["   "], ["\n\n"]])("SM06 blank text %j cannot be sent", async (text) => {
    const u = await openEdit();

    await type(u, text);
    expect(sendBtn(u).disabled).toBe(true);
    await act(async () => void fireEvent.keyDown(box(u), { key: "Enter" }));
    expect(u.api.count(CHAT)).toBe(0);
  });

  // AC-7
  it("SM06 while the reply streams: thinking line, no send, no finish; both come back after done", async () => {
    const stream = openStream();
    const u = await openEdit({ [CHAT]: () => stream.response });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");
    expect(u.getByText(W.thinking)).toBeTruthy();
    await type(u, "อีกเรื่อง");
    expect(box(u).value).toBe("อีกเรื่อง");
    expect(sendBtn(u).disabled).toBe(true);
    expect(finishBtn(u).disabled).toBe(true);

    await stream.push(token("โอเค"));
    expect(u.queryByText(W.thinking)).toBeNull();
    expect(sendBtn(u).disabled).toBe(true);

    await stream.push(done);
    await stream.close();
    await settle();
    expect(sendBtn(u).disabled).toBe(false);
    expect(finishBtn(u).disabled).toBe(false);
  });

  // AC-8
  it("SM06 tokens join into one tutor message", async () => {
    const u = await openEdit({ [CHAT]: () => sseResponse(sseText("scope_chat.txt")) });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");

    expect(messages(u.container)).toEqual([
      ["tutor", W.greeting],
      ["user", "การจัดกลุ่มอาจารย์เน้นมาก"],
      ["tutor", "อ๋อ งั้นดันขึ้นให้เป็นสามดาวละกัน ที่ให้สองดาวตอนแรกเพราะในชีทมีแค่หน้าเดียว"],
    ]);
  });

  it("SM06 there is no mic button in the scope chat (voice is out of scope)", async () => {
    const u = await openEdit();

    expect(u.queryByRole("button", { name: /ไมค์|พูด/ })).toBeNull();
  });
});

describe("S13 when it does not work", () => {
  // AC-16
  it("SM06 a question back (no patch) shows as a tutor message and the list stays", async () => {
    const u = await openEdit({
      [CHAT]: () => sseResponse(token("หาหัวข้อที่พูดถึงไม่เจอ ช่วยบอกชื่อหัวข้ออีกทีได้ไหม") + done),
    });
    const before = tagOf(u.container, "t7")?.textContent;

    await send(u, "อันนั้นเน้นมาก");

    expect(messages(u.container).at(-1)).toEqual(["tutor", "หาหัวข้อที่พูดถึงไม่เจอ ช่วยบอกชื่อหัวข้ออีกทีได้ไหม"]);
    expect(tagOf(u.container, "t7")?.textContent).toBe(before);
    expect(u.queryByRole("alert")).toBeNull();
  });

  // AC-17
  it("SM06 422 message_too_long: the text goes back to the box, not into the chat", async () => {
    const u = await openEdit({ [CHAT]: apiError(422, "message_too_long") });

    await send(u, "ยาวมาก");

    expect(messages(u.container)).toEqual([["tutor", W.greeting]]);
    expect(box(u).value).toBe("ยาวมาก");
    expect(u.getByRole("alert").textContent).toContain(W.tooLong);
  });

  // AC-18
  it.each([
    ["429 rate_limited", apiError(429, "rate_limited"), W.rateLimited],
    ["503 db_unavailable", apiError(503, "db_unavailable"), W.sendFailed],
    ["a network failure", () => Promise.reject(new TypeError("Failed to fetch")), W.sendFailed],
  ])("SM06 %s: the text goes back to the box with its message", async (_name, handler, text) => {
    const u = await openEdit({ [CHAT]: handler as Handler });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");

    expect(messages(u.container)).toEqual([["tutor", W.greeting]]);
    expect(box(u).value).toBe("การจัดกลุ่มอาจารย์เน้นมาก");
    expect(u.getByRole("alert").textContent).toContain(text);
    expect(sendBtn(u).disabled).toBe(false);
  });

  // AC-19
  it("SM06 409 scope_not_ready: the text goes back, with a reload of the scope", async () => {
    const u = await openEdit({ [CHAT]: apiError(409, "scope_not_ready"), [SCOPE]: [draft, draft] });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");

    expect(box(u).value).toBe("การจัดกลุ่มอาจารย์เน้นมาก");
    expect(u.getByRole("alert").textContent).toContain(W.notReady);
    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.reload })));
    await settle();
    expect(u.api.count(SCOPE)).toBe(2);
  });

  // AC-20
  it("SM07 an error after a patch keeps the patch and says the tutor cannot answer now", async () => {
    const u = await openEdit({
      [CHAT]: () =>
        sseResponse(
          patch("t7", { stars: 3, reason: "คุณบอกว่าอาจารย์เน้นมาก" }) +
            `event: error\ndata: ${JSON.stringify({ code: "ai_unavailable", message: "x" })}\n\n` +
            done,
        ),
    });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");

    expect(tagOf(u.container, "t7")?.textContent).toContain("สำคัญมาก");
    expect(messages(u.container).at(-1)).toEqual(["tutor", W.aiDown]);
    expect(sendBtn(u).disabled).toBe(true); // empty box
    await act(async () => void fireEvent.change(box(u), { target: { value: "อีกที" } }));
    expect(sendBtn(u).disabled).toBe(false);
  });

  // AC-21
  it("SM06 401 goes to the login page with no alert", async () => {
    const u = await openEdit({ [CHAT]: () => json({ error: { code: "unauthorized", message: "x" } }, 401) });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");

    expect(toLogin).toHaveBeenCalled();
    expect(u.queryByRole("alert")).toBeNull();
  });

  // AC-22
  it("SM06 a stream that stops after a token keeps what came and lets the user send again", async () => {
    const stream = openStream();
    const u = await openEdit({ [CHAT]: () => stream.response });

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");
    await stream.push(token("อ๋อ งั้น"));
    await stream.close();
    await settle();

    expect(messages(u.container).at(-1)).toEqual(["tutor", "อ๋อ งั้น"]);
    await type(u, "ต่อ");
    expect(sendBtn(u).disabled).toBe(false);
    expect(finishBtn(u).disabled).toBe(false);
  });
});
