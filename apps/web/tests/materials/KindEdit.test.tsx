import { act, cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadPage } from "@/components/materials/UploadPage";
import { API, PREP, json, material, mockApi, pending, polls, type Handler, type Material } from "./helpers";

// Spec: specs/features/exam-prep/material-kind-edit.md · AC-1 to AC-11, AC-a11y (CM-06).
// The kinds step opens at once when the list has files not confirmed yet (upload-page.md §2.1.2).

vi.mock("@/components/materials/poll", () => ({ POLL_MS: 20 }));
vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-7" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const LIST = `GET /exam-preps/${PREP}/materials`;
const CONFIRM = `POST /exam-preps/${PREP}/materials/confirm`;
const CONFIRM_BUTTON = "ยืนยันแล้วเริ่มประมวลผล";
const KINDS = ["ชีทเรียน", "สไลด์", "ข้อสอบเก่า", "โน้ต", "อื่นๆ"];

const ch3 = (over: Partial<Material> = {}) =>
  material("m1", { file_name: "ch3.pdf", status: "classified", kind: "past_exam", kind_confidence: 0.55, ...over });
const slides = (over: Partial<Material> = {}) =>
  material("m2", { file_name: "slides.pdf", status: "classified", kind: "slides", kind_confidence: 0.9, ...over });

async function open(routes: Record<string, Handler | Handler[]>) {
  const api = mockApi(routes);
  const navigate = vi.fn();
  const utils = render(<UploadPage prepId={PREP} navigate={navigate} />);
  await utils.findByText("AI เดาไว้แบบนี้");
  await waitFor(() => expect(utils.queryByText("กำลังโหลด…")).toBeNull());
  return { ...utils, api, navigate };
}

type Utils = Awaited<ReturnType<typeof open>>;
const row = (u: Utils, id: string) => u.container.querySelector<HTMLElement>(`[data-material-id="${id}"]`)!;
const editBtn = (u: Utils, file: string) => u.getByRole("button", { name: `แก้ประเภทของ ${file}` }) as HTMLButtonElement;
const group = (u: Utils, file: string) => u.queryByRole("radiogroup", { name: `ประเภทของ ${file}` });
const pick = (u: Utils, file: string, kind: string) =>
  act(async () => void fireEvent.click(within(group(u, file)!).getByRole("radio", { name: kind })));
const bodies = (u: Utils) =>
  u.api.calls.filter((c) => c.key === CONFIRM).map((c) => JSON.parse(String(c.init.body)));

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("edit the kind the AI guessed (CM-06)", () => {
  // AC-1
  it("CM06 a classified row shows the guess, its confidence and a แก้ button, with the choices closed", async () => {
    const u = await open({ [LIST]: () => json([ch3()]) });

    expect(within(row(u, "m1")).getByText("ข้อสอบเก่า")).toBeTruthy();
    expect(within(row(u, "m1")).getByText("มั่นใจ 55%")).toBeTruthy();
    expect(editBtn(u, "ch3.pdf")).toBeTruthy();
    expect(group(u, "ch3.pdf")).toBeNull();
  });

  // AC-2
  it("CM06 แก้ opens the five kinds in order with the guess picked; เสร็จ closes them", async () => {
    const u = await open({ [LIST]: () => json([ch3()]) });

    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));

    const radios = within(group(u, "ch3.pdf")!).getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((r) => r.labels?.[0]?.textContent?.trim())).toEqual(KINDS);
    expect(radios.filter((r) => r.checked).map((r) => r.labels?.[0]?.textContent?.trim())).toEqual(["ข้อสอบเก่า"]);

    await act(async () => void fireEvent.click(u.getByRole("button", { name: "เสร็จ" })));
    expect(group(u, "ch3.pdf")).toBeNull();
  });

  // AC-3
  it("CM06 another kind shows คุณแก้แล้ว instead of the confidence; picking the guess again goes back", async () => {
    const u = await open({ [LIST]: () => json([ch3()]) });
    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));

    await pick(u, "ch3.pdf", "ชีทเรียน");
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "เสร็จ" })));
    expect(within(row(u, "m1")).getByText("ชีทเรียน")).toBeTruthy();
    expect(within(row(u, "m1")).getByText("คุณแก้แล้ว")).toBeTruthy();
    expect(within(row(u, "m1")).queryByText(/มั่นใจ/)).toBeNull();

    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));
    await pick(u, "ch3.pdf", "ข้อสอบเก่า");
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "เสร็จ" })));
    expect(within(row(u, "m1")).getByText("มั่นใจ 55%")).toBeTruthy();
    expect(within(row(u, "m1")).queryByText("คุณแก้แล้ว")).toBeNull();
  });

  // AC-4
  it("CM06 confirm sends the picked kind, and the guess for rows not edited, in the API order", async () => {
    const u = await open({ [LIST]: () => json([ch3(), slides()]), [CONFIRM]: () => json({ queued: 2 }, 202) });
    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));
    await pick(u, "ch3.pdf", "ชีทเรียน");

    await act(async () => void fireEvent.click(u.getByRole("button", { name: CONFIRM_BUTTON })));

    await waitFor(() => expect(u.navigate).toHaveBeenCalledWith(`/preps/${PREP}/progress`));
    expect(bodies(u)).toEqual([
      {
        materials: [
          { id: "m1", kind: "sheet" },
          { id: "m2", kind: "slides" },
        ],
      },
    ]);
  });

  // AC-6
  it("CM06 a file the AI could not type asks the user to pick, and confirm waits for it", async () => {
    const u = await open({ [LIST]: () => json([ch3({ kind: null, kind_confidence: null })]), [CONFIRM]: () => json({ queued: 1 }, 202) });

    expect(within(row(u, "m1")).getByText("AI ไม่แน่ใจว่าเป็นไฟล์ประเภทไหน เลือกให้หน่อย")).toBeTruthy();
    const radios = within(group(u, "ch3.pdf")!).getAllByRole("radio") as HTMLInputElement[];
    expect(radios.some((r) => r.checked)).toBe(false);
    expect((u.getByRole("button", { name: CONFIRM_BUTTON }) as HTMLButtonElement).disabled).toBe(true);

    await pick(u, "ch3.pdf", "โน้ต");
    expect((u.getByRole("button", { name: CONFIRM_BUTTON }) as HTMLButtonElement).disabled).toBe(false);
    await act(async () => void fireEvent.click(u.getByRole("button", { name: CONFIRM_BUTTON })));

    await waitFor(() => expect(bodies(u)).toEqual([{ materials: [{ id: "m1", kind: "notes" }] }]));
  });

  // AC-7
  it("CM06 a pick stays when a poll brings a new list", async () => {
    const u = await open({
      [LIST]: [
        () => json([ch3(), material("m2", { file_name: "slides.pdf" })]),
        () => json([ch3(), slides()]),
      ],
      [CONFIRM]: () => json({ queued: 2 }, 202),
    });
    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));
    await pick(u, "ch3.pdf", "ชีทเรียน");

    await polls(3);
    await waitFor(() => expect(u.getByRole("button", { name: CONFIRM_BUTTON })).toHaveProperty("disabled", false));

    expect(within(row(u, "m1")).getByText("คุณแก้แล้ว")).toBeTruthy();
    await act(async () => void fireEvent.click(u.getByRole("button", { name: CONFIRM_BUTTON })));
    await waitFor(() => expect(bodies(u)[0].materials[0]).toEqual({ id: "m1", kind: "sheet" }));
  });

  // AC-8
  it("CM06 a pick stays after 409 not_classified reloads the list", async () => {
    const u = await open({
      [LIST]: () => json([ch3()]),
      [CONFIRM]: [() => json({ error: { code: "not_classified", message: "x" } }, 409), () => json({ queued: 1 }, 202)],
    });
    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));
    await pick(u, "ch3.pdf", "ชีทเรียน");

    await act(async () => void fireEvent.click(u.getByRole("button", { name: CONFIRM_BUTTON })));
    await waitFor(() => expect(u.getByRole("button", { name: CONFIRM_BUTTON })).toHaveProperty("disabled", false));
    expect(within(row(u, "m1")).getByText("ชีทเรียน")).toBeTruthy();

    await act(async () => void fireEvent.click(u.getByRole("button", { name: CONFIRM_BUTTON })));
    await waitFor(() => expect(bodies(u)).toHaveLength(2));
    expect(bodies(u)[1]).toEqual({ materials: [{ id: "m1", kind: "sheet" }] });
  });

  // AC-9
  it("CM06 while the confirm is sent, แก้ and the choices are locked", async () => {
    const reply = pending();
    const u = await open({ [LIST]: () => json([ch3(), slides()]), [CONFIRM]: reply.handler });
    await act(async () => void fireEvent.click(editBtn(u, "ch3.pdf")));

    await act(async () => void fireEvent.click(u.getByRole("button", { name: CONFIRM_BUTTON })));

    expect((u.getByRole("button", { name: "เสร็จ" }) as HTMLButtonElement).disabled).toBe(true);
    expect(editBtn(u, "slides.pdf").disabled).toBe(true);
    const radios = within(group(u, "ch3.pdf")!).getAllByRole("radio") as HTMLInputElement[];
    expect(radios.every((r) => r.disabled)).toBe(true);
    await reply.release(json({ queued: 2 }, 202));
  });

  // AC-10
  it("CM06 there is no separate skip button, and the line under the title says how to edit", async () => {
    const u = await open({ [LIST]: () => json([ch3()]) });

    expect(u.queryByRole("button", { name: "ถูกหมดแล้ว ข้ามเลย" })).toBeNull();
    expect(u.getByText("ถ้าประเภทไหนผิดกด “แก้” · ถูกหมดแล้วกดยืนยันได้เลย")).toBeTruthy();
  });

  // AC-11
  it("CM06 rows still being looked at, or that failed, have no แก้", async () => {
    const u = await open({
      [LIST]: () =>
        json([
          ch3(),
          material("m2", { file_name: "wait.pdf" }),
          material("m3", { file_name: "broken.pdf", status: "failed", error: "เปิดไฟล์นี้ไม่ได้" }),
        ]),
    });

    expect(within(row(u, "m2")).queryByRole("button", { name: /แก้ประเภท/ })).toBeNull();
    expect(within(row(u, "m3")).queryByRole("button", { name: /แก้ประเภท/ })).toBeNull();
  });

  // AC-a11y
  it("CM06 two files with the same name get groups told apart by their row number", async () => {
    const u = await open({
      [LIST]: () => json([ch3({ file_name: "a.pdf" }), slides({ file_name: "a.pdf" })]),
    });

    expect(u.getByRole("button", { name: "แก้ประเภทของ a.pdf" })).toBeTruthy();
    expect(u.getByRole("button", { name: "แก้ประเภทของ a.pdf (2)" })).toBeTruthy();
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "แก้ประเภทของ a.pdf (2)" })));
    expect(u.getByRole("radiogroup", { name: "ประเภทของ a.pdf (2)" })).toBeTruthy();
  });
});
