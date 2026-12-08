import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScopeChanges } from "@/components/scope/ScopeChanges";
import { ScopeReview } from "@/components/scope/ScopeReview";
import { loginRedirect } from "@/lib/auth";
import changesFixture from "../fixtures/scope/scope-changes-s14.json";
import scopeFixture from "../fixtures/scope/scope-s12.json";
import {
  API,
  CHANGES,
  CONFIRM,
  PREP,
  ROOM,
  SCOPE,
  W,
  apiError,
  json,
  mockApi,
  settle,
  type Handler,
} from "./scopeChatHelpers";

// Spec: specs/features/scope/scope-chat-web.md §2.5 · AC-23 to AC-32 (SM-08).
// `before` / `after` use the key `importance` (api.md v1.28 of #188 · §10 item 4).

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-8" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

type Change = (typeof changesFixture)[number];
const change = (over: Partial<Record<keyof Change, unknown>>) => ({ ...changesFixture[0], ...over });
const draft = () => json(scopeFixture);
const LOADED = "สรุปสิ่งที่แก้ไป";
const FINAL_CONFIRM = "ยืนยัน แล้วเริ่มติว";
const BACK = "ย้อนไปแก้อีก";

async function open(routes: Record<string, Handler | Handler[]>, wait = true) {
  const api = mockApi({ [SCOPE]: draft, [CHANGES]: () => json(changesFixture), ...routes });
  const navigate = vi.fn();
  const utils = render(<ScopeChanges prepId={PREP} navigate={navigate} />);
  if (wait) await waitFor(() => expect(utils.getByText(LOADED)).toBeTruthy());
  await settle();
  return { ...utils, api, navigate };
}

/** Change rows in screen order, as text. */
const changeRows = (el: HTMLElement) =>
  [...el.querySelectorAll<HTMLElement>("[data-change-id]")].map((r) => r.textContent ?? "");
/** Final scope rows in screen order, as text. */
const finalRows = (el: HTMLElement) => [...el.querySelectorAll<HTMLElement>("[data-final-topic]")];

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

describe("S13 → S14", () => {
  // AC-23
  it("SM08 แก้เสร็จแล้ว goes to the change summary", async () => {
    mockApi({ [SCOPE]: draft });
    const navigate = vi.fn();
    const u = render(<ScopeReview prepId={PREP} navigate={navigate} />);
    await waitFor(() => expect(u.getByRole("button", { name: W.edit })).toBeTruthy());
    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.edit })));

    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.finish })));

    expect(navigate).toHaveBeenCalledWith(`/preps/${PREP}/scope/changes`);
  });
});

describe("S14 change summary (SM-08)", () => {
  // AC-24
  it("SM08 shows each change with before → after and the reason, oldest first", async () => {
    const u = await open({});

    expect(u.getByText("ตรวจอีกรอบก่อนเริ่มติว · กดย้อนไปแก้เพิ่มได้")).toBeTruthy();
    const list = changeRows(u.container);
    expect(list).toHaveLength(2);
    expect(list[0]).toContain("การจัดกลุ่ม");
    expect(list[0]).toContain("สำคัญปานกลาง → สำคัญมาก");
    expect(list[0]).toContain("เพราะคุณบอกว่าอาจารย์เน้นมาก");
    expect(list[1]).toContain("กำลังสาม");
    expect(list[1]).toContain("สำคัญน้อย → ไม่เอา");
    expect(list[1]).toContain("เพราะคุณบอกว่าไม่ต้องเรียน");
  });

  // AC-25
  it.each([
    ["rename", { op: "rename", before: { name: "ลิมิต" }, after: { name: "ลิมิตและความต่อเนื่อง" } }, "ลิมิต → ลิมิตและความต่อเนื่อง"],
    ["reorder", { op: "reorder", before: { order: 4 }, after: { order: 1 } }, "ข้อ 4 → ข้อ 1"],
    ["add_topic", { op: "add_topic", before: null, after: { name: "อนุพันธ์ย่อย", importance: 3 } }, "เพิ่มหัวข้อใหม่ · สำคัญมาก"],
    ["exclude_skill", { op: "exclude_skill", before: { skill_name: "โจทย์ปัญหา" }, after: { skill_name: "โจทย์ปัญหา" } }, "ไม่เอาโจทย์แบบ โจทย์ปัญหา"],
    ["include_skill", { op: "include_skill", before: { skill_name: "โจทย์ปัญหา" }, after: { skill_name: "โจทย์ปัญหา" } }, "เอาโจทย์แบบ โจทย์ปัญหา กลับมา"],
    ["include", { op: "include", before: { importance: 0 }, after: { importance: 2 } }, "ไม่เอา → สำคัญปานกลาง"],
  ])("SM08 shows %s", async (_op, over, text) => {
    const u = await open({ [CHANGES]: () => json([change(over)]) });

    expect(changeRows(u.container)[0]).toContain(text);
  });

  it.each([
    ["before null", { before: null }],
    ["after without the key", { after: {} }],
    ["an unknown importance", { before: { importance: 7 } }],
    ["the old key stars", { before: { stars: 2 }, after: { stars: 3 } }],
  ])("SM08 %s shows the topic with เปลี่ยนแล้ว, no crash", async (_name, over) => {
    const u = await open({ [CHANGES]: () => json([change(over)]) });

    expect(changeRows(u.container)[0]).toContain("การจัดกลุ่ม");
    expect(changeRows(u.container)[0]).toContain("เปลี่ยนแล้ว");
  });

  it("SM08 no reason → no เพราะ", async () => {
    const u = await open({ [CHANGES]: () => json([change({ reason: null })]) });

    expect(changeRows(u.container)[0]).not.toContain("เพราะ");
  });

  // AC-26
  it("SM08 a change by the system is marked and has no เพราะ", async () => {
    const u = await open({ [CHANGES]: () => json([change({ actor: "system", reason: "ปรับตามหัวข้อที่ต่อยอด" })]) });

    expect(changeRows(u.container)[0]).toContain("ระบบปรับตาม");
    expect(changeRows(u.container)[0]).not.toContain("เพราะ");
  });

  // AC-27
  it("SM08 no changes says so, and confirm is still there", async () => {
    const u = await open({ [CHANGES]: () => json([]) });

    expect(u.getByText("ยังไม่ได้แก้อะไร")).toBeTruthy();
    expect(u.getByRole("button", { name: FINAL_CONFIRM })).toBeTruthy();
  });

  // AC-28
  it("SM08 the final scope lists the topics not excluded, by order, with tags", async () => {
    const topics = [
      { ...scopeFixture.topics[1], order: 2 },
      { ...scopeFixture.topics[0], order: 1 },
      { ...scopeFixture.topics[5], stars: 0, order: 3 },
      { ...scopeFixture.topics[4], order: 4 },
    ];
    const u = await open({ [SCOPE]: () => json({ ...scopeFixture, topics }) });

    expect(u.getByText("ขอบเขตสุดท้าย · 3 หัวข้อ")).toBeTruthy();
    const final = finalRows(u.container);
    expect(final.map((r) => r.getAttribute("data-final-topic"))).toEqual(["t1", "t2", "t7"]);
    expect(final[1].querySelector("[data-importance]")?.textContent).toContain("สำคัญมาก");
  });
});

describe("S14 buttons", () => {
  // AC-29
  it("SM08 confirm sends once and goes to the room", async () => {
    let release!: (r: Response) => void;
    const u = await open({ [CONFIRM]: () => new Promise<Response>((r) => (release = r)) });

    fireEvent.click(u.getByRole("button", { name: FINAL_CONFIRM }));
    fireEvent.click(u.getByRole("button", { name: FINAL_CONFIRM }));
    await settle(); // the request goes out after the token is read (May ok, 2 Dec)
    await act(async () => release(json({ scope_version_id: "v1", confirmed_at: "2026-12-02T00:00:00Z" }, 201)));
    await settle();

    expect(u.api.count(CONFIRM)).toBe(1);
    expect(u.navigate).toHaveBeenCalledWith(ROOM);
  });

  it("SM08 confirmed already (409 scope_already_confirmed) also goes to the room", async () => {
    const u = await open({ [CONFIRM]: apiError(409, "scope_already_confirmed") });

    await act(async () => void fireEvent.click(u.getByRole("button", { name: FINAL_CONFIRM })));
    await settle();

    expect(u.navigate).toHaveBeenCalledWith(ROOM);
  });

  it.each([
    ["409 scope_empty", apiError(409, "scope_empty"), "ไม่มีหัวข้อให้ติว ทุกหัวข้อถูกตัดออก"],
    ["503", apiError(503, "db_unavailable"), "ยืนยันไม่สำเร็จ ลองอีกครั้งนะ"],
  ])("SM08 confirm %s shows its message and stays", async (_name, handler, text) => {
    const u = await open({ [CONFIRM]: handler });

    await act(async () => void fireEvent.click(u.getByRole("button", { name: FINAL_CONFIRM })));
    await settle();

    expect(u.getByRole("alert").textContent).toContain(text);
    expect(u.navigate).not.toHaveBeenCalled();
    expect((u.getByRole("button", { name: FINAL_CONFIRM }) as HTMLButtonElement).disabled).toBe(false);
  });

  // AC-30
  it("SM08 ย้อนไปแก้อีก goes back to the chat edit", async () => {
    const u = await open({});

    await act(async () => void fireEvent.click(u.getByRole("button", { name: BACK })));

    expect(u.navigate).toHaveBeenCalledWith(`/preps/${PREP}/scope?edit=1`);
  });

  // AC-31
  it("SM08 a confirmed scope has no confirm button, only a link to the room", async () => {
    const u = await open({ [SCOPE]: () => json({ ...scopeFixture, status: "confirmed" }) });

    expect(u.queryByRole("button", { name: FINAL_CONFIRM })).toBeNull();
    expect(u.getByText("ยืนยันขอบเขตแล้ว")).toBeTruthy();
    expect(u.getByRole("link", { name: "ไปห้องติว" }).getAttribute("href")).toBe(ROOM);
  });
});

describe("S14 loading fails (AC-32)", () => {
  it.each([
    ["404", apiError(404, "not_found"), "ไม่พบการเตรียมสอบนี้"],
    ["409 scope_not_ready", apiError(409, "scope_not_ready"), "ระบบยังอ่านไฟล์ไม่เสร็จ"],
    ["503", apiError(503, "db_unavailable"), "โหลดสรุปไม่สำเร็จ"],
  ])("SM08 changes %s shows its message", async (_name, handler, text) => {
    const u = await open({ [CHANGES]: handler }, false);

    expect(await u.findByText(text)).toBeTruthy();
    expect(u.queryByRole("button", { name: FINAL_CONFIRM })).toBeNull();
  });

  it("SM08 ลองใหม่ loads again", async () => {
    const u = await open({ [CHANGES]: [apiError(503, "db_unavailable"), () => json(changesFixture)] }, false);

    await u.findByText("โหลดสรุปไม่สำเร็จ");
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "ลองใหม่" })));

    await waitFor(() => expect(changeRows(u.container)).toHaveLength(2));
  });

  it("SM08 401 shows no error", async () => {
    const u = await open({ [CHANGES]: () => json({ error: { code: "unauthorized", message: "x" } }, 401) }, false);
    await settle();

    expect(toLogin).toHaveBeenCalled();
    expect(u.queryByText("โหลดสรุปไม่สำเร็จ")).toBeNull();
  });
});
