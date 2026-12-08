import { cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadPage } from "@/components/materials/UploadPage";
import { loginRedirect } from "@/lib/auth";
import { API, PREP, apiError, file, json, material, mockApi, type Handler } from "./helpers";

// Self-review of PR #189 (material-note.md §2.1, §2.2): a file error at /uploaded is not called a
// note problem, a refused note keeps its row on the page, and same-named files get distinct labels.

vi.mock("@/components/materials/poll", () => ({ POLL_MS: 20 }));
vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-3" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const LIST = `GET /exam-preps/${PREP}/materials`;
const CREATE = `POST /exam-preps/${PREP}/materials`;
const uploaded = (id: string) => `POST /materials/${id}/uploaded`;
const ticket = (id: string): Handler => () =>
  json({ material_id: id, upload_url: `https://storage.test/${id}`, path: `t/${PREP}/${id}` }, 200, { "X-Stub": "true" });
const REFUSED = "เขียนกำกับยาวเกินไปหรือมีตัวอักษรที่ใช้ไม่ได้";

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  vi.spyOn(loginRedirect, "go").mockImplementation(vi.fn());
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function open(routes: Record<string, Handler | Handler[]>) {
  const api = mockApi({ [LIST]: () => json([]), ...routes });
  const utils = render(<UploadPage prepId={PREP} navigate={vi.fn()} />);
  await utils.findByText("ใส่สิ่งที่จะใช้สอบ");
  return { ...utils, api };
}
const choose = (el: HTMLElement, ...files: File[]) =>
  fireEvent.change(within(el).getByLabelText("เลือกไฟล์"), { target: { files } });
const send = (utils: ReturnType<typeof render>) =>
  fireEvent.click(utils.getByRole("button", { name: "ส่งทั้งหมดให้ AI อ่าน" }));

describe("UploadPage · note self-review fixes", () => {
  it.each([
    ["unsupported_type", "ไฟล์ชนิดนี้ยังไม่รองรับ"],
    ["file_too_large", "ไฟล์ใหญ่เกินไป"],
  ])("CM04 a %s at /uploaded on a row with a note names the file problem, not the note", async (code, text) => {
    const utils = await open({ [CREATE]: [ticket("m1")], [uploaded("m1")]: apiError(422, code) });
    choose(utils.container, file("a.pdf", 1_000, "application/pdf"));
    fireEvent.change(utils.getByLabelText("เขียนกำกับ a.pdf"), { target: { value: "โน้ต" } });

    send(utils);

    expect(await utils.findByText(text)).toBeTruthy();
    expect(utils.queryByText(REFUSED)).toBeNull();
  });

  it("CM04 when one file is sent and another's note is refused, the page stays so the note can be fixed", async () => {
    const utils = await open({
      [CREATE]: [ticket("m1"), ticket("m2")],
      [uploaded("m1")]: () => json(material("m1"), 202),
      [uploaded("m2")]: apiError(422, "validation_error"),
    });
    choose(utils.container, file("a.pdf", 1_000, "application/pdf"), file("b.pdf", 1_000, "application/pdf"));
    fireEvent.change(utils.getByLabelText("เขียนกำกับ b.pdf"), { target: { value: "ยาวมาก" } });

    send(utils);

    expect(await utils.findByText(REFUSED)).toBeTruthy();
    expect(utils.getByText("ใส่สิ่งที่จะใช้สอบ")).toBeTruthy();
    await waitFor(() => expect((utils.getByLabelText("เขียนกำกับ b.pdf") as HTMLTextAreaElement).disabled).toBe(false));
  });

  it("NFR-A1 two files with the same name get distinct note labels", async () => {
    const utils = await open({});

    choose(utils.container, file("sheet.pdf", 1_000, "application/pdf"), file("sheet.pdf", 2_000, "application/pdf"));

    expect(utils.getByLabelText("เขียนกำกับ sheet.pdf (1)")).toBeTruthy();
    expect(utils.getByLabelText("เขียนกำกับ sheet.pdf (2)")).toBeTruthy();
  });
});
