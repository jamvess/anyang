import { act, cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadPage } from "@/components/materials/UploadPage";
import { API, PREP, json, material, mockApi, pending, polls, type Handler, type Material } from "./helpers";

// Self-review fixes of PR #192 (specs/features/exam-prep/material-kind-edit.md). New tests; KindEdit.test.tsx is unchanged.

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
const ch3 = (over: Partial<Material> = {}) =>
  material("m1", { file_name: "ch3.pdf", status: "classified", kind: "past_exam", kind_confidence: 0.55, ...over });

const wait = () => material("m2", { file_name: "b.pdf" });

async function open(routes: Record<string, Handler | Handler[]>) {
  mockApi(routes);
  const utils = render(<UploadPage prepId={PREP} navigate={vi.fn()} />);
  await utils.findByText("AI เดาไว้แบบนี้");
  await waitFor(() => expect(utils.queryByText("กำลังโหลด…")).toBeNull());
  return utils;
}
type Utils = Awaited<ReturnType<typeof open>>;
const row = (u: Utils, id: string) => u.container.querySelector<HTMLElement>(`[data-material-id="${id}"]`)!;
const group = (u: Utils, file: string) => u.queryByRole("radiogroup", { name: `ประเภทของ ${file}` });

beforeEach(() => vi.stubEnv("NEXT_PUBLIC_API_URL", API));
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("kind edit self-review fixes", () => {
  it("CM06 a confirm that fails on the network folds the open choices too", async () => {
    const u = await open({ [LIST]: () => json([ch3()]), [CONFIRM]: () => Promise.reject(new TypeError("offline")) });
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "แก้ประเภทของ ch3.pdf" })));

    await act(async () => void fireEvent.click(u.getByRole("button", { name: "ยืนยันแล้วเริ่มประมวลผล" })));
    await waitFor(() => expect(u.getByRole("alert")).toBeTruthy());

    expect(group(u, "ch3.pdf")).toBeNull();
  });

  it("CM06 once a kind is picked for a file the AI could not type, the row stops asking", async () => {
    const u = await open({ [LIST]: () => json([ch3({ kind: null, kind_confidence: null })]) });

    await act(async () => void fireEvent.click(within(group(u, "ch3.pdf")!).getByRole("radio", { name: "โน้ต" })));

    expect(within(row(u, "m1")).queryByText("AI ไม่แน่ใจว่าเป็นไฟล์ประเภทไหน เลือกให้หน่อย")).toBeNull();
    expect(within(row(u, "m1")).getByText("คุณแก้แล้ว")).toBeTruthy();
  });

  it("CM06 choices of a row that went back to uploaded do not reopen by themselves", async () => {
    // The second poll waits for the test, so the choices are open before the row changes (no timing race).
    const back = pending();
    const u = await open({
      // m2 still being looked at keeps the page polling
      [LIST]: [
        () => json([ch3(), wait()]),
        back.handler,
        () => json([ch3(), material("m2", { file_name: "b.pdf", status: "classified", kind: "notes" })]),
      ],
    });
    await act(async () => void fireEvent.click(u.getByRole("button", { name: "แก้ประเภทของ ch3.pdf" })));
    expect(group(u, "ch3.pdf")).not.toBeNull();

    await back.release(json([ch3({ status: "uploaded", kind: null }), wait()]));
    await waitFor(() => expect(group(u, "ch3.pdf")).toBeNull());
    await polls(4);
    await waitFor(() => expect(u.getByRole("button", { name: "แก้ประเภทของ ch3.pdf" })).toBeTruthy());

    expect(group(u, "ch3.pdf")).toBeNull();
  });

  it("CM06 the แก้ / เสร็จ button says which file it is for and whether its choices are open", async () => {
    const u = await open({ [LIST]: () => json([ch3()]) });
    const button = u.getByRole("button", { name: "แก้ประเภทของ ch3.pdf" });
    expect(button.getAttribute("aria-expanded")).toBe("false");

    await act(async () => void fireEvent.click(button));

    const done = u.getByRole("button", { name: "เสร็จ", description: "ch3.pdf" });
    expect(done.getAttribute("aria-expanded")).toBe("true");
    expect(done.getAttribute("aria-controls")).toBe(group(u, "ch3.pdf")!.id);
  });
});
