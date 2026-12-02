import { cleanup, fireEvent, render, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UploadPage } from "@/components/materials/UploadPage";
import { loginRedirect } from "@/lib/auth";
import { API, PREP, apiError, file, json, material, mockApi, pending, type Handler } from "./helpers";

// Spec: specs/features/exam-prep/material-note.md §2 · AC-1 to AC-6 (CM-04).
// Interfaces expected (built by /implement-feature): each [data-file-row] of UploadPage has a textarea
// labelled "เขียนกำกับ {file name}"; POST /materials/{id}/uploaded sends {user_note} only when it has text.
// The reviewed UploadPage.test.tsx (body {} without a note) is AC-7 and is not changed.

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
const accepted = (id: string) => () => json(material(id), 202);

const INTRO = "เขียนกำกับไว้ได้เลยถ้ามีอะไรอยากบอก AI · ไม่เขียนก็ได้";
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
const note = (utils: ReturnType<typeof render>, name: string) =>
  utils.getByLabelText(`เขียนกำกับ ${name}`) as HTMLTextAreaElement;
const write = (utils: ReturnType<typeof render>, name: string, text: string) =>
  fireEvent.change(note(utils, name), { target: { value: text } });
const send = (utils: ReturnType<typeof render>) =>
  fireEvent.click(utils.getByRole("button", { name: "ส่งทั้งหมดให้ AI อ่าน" }));
const bodyOf = (api: Awaited<ReturnType<typeof open>>["api"], id: string) =>
  JSON.parse(String(api.calls.find((c) => c.key === uploaded(id))!.init.body));

describe("UploadPage · a note on each file (CM-04)", () => {
  it("CM04 the page invites a note, and each chosen file has its own empty note box (AC-1)", async () => {
    const utils = await open({});

    choose(utils.container, file("sheet-01.pdf", 1_000, "application/pdf"), file("midterm.pdf", 1_000, "application/pdf"));

    expect(utils.getByText(INTRO)).toBeTruthy();
    for (const name of ["sheet-01.pdf", "midterm.pdf"]) {
      const box = note(utils, name);
      expect(box.tagName).toBe("TEXTAREA");
      expect(box.getAttribute("placeholder")).toBe("เขียนกำกับ (ไม่บังคับ)");
      expect(box.value).toBe("");
      expect(box.closest("[data-file-row]")).toBeTruthy();
    }
  });

  it("CM04 a written note goes with its own file as typed; a file with no note sends {} (AC-2)", async () => {
    const utils = await open({
      [CREATE]: [ticket("m1"), ticket("m2")],
      [uploaded("m1")]: accepted("m1"),
      [uploaded("m2")]: accepted("m2"),
    });
    choose(utils.container, file("sheet-01.pdf", 1_000, "application/pdf"), file("midterm.pdf", 1_000, "application/pdf"));

    write(utils, "midterm.pdf", "  ของรุ่นพี่ คนละอาจารย์ ");
    send(utils);

    await waitFor(() => expect(utils.api.count(uploaded("m2"))).toBe(1));
    expect(bodyOf(utils.api, "m1")).toEqual({});
    expect(bodyOf(utils.api, "m2")).toEqual({ user_note: "  ของรุ่นพี่ คนละอาจารย์ " });
    const call = utils.api.calls.find((c) => c.key === uploaded("m2"))!;
    expect(new Headers(call.init.headers).get("Authorization")).toBe("Bearer t-3");
  });

  it("CM04 a note of only spaces and line breaks sends {} (AC-3)", async () => {
    const utils = await open({ [CREATE]: [ticket("m1")], [uploaded("m1")]: accepted("m1") });
    choose(utils.container, file("sheet-01.pdf", 1_000, "application/pdf"));

    write(utils, "sheet-01.pdf", "  \n \n ");
    send(utils);

    await waitFor(() => expect(utils.api.count(uploaded("m1"))).toBe(1));
    expect(bodyOf(utils.api, "m1")).toEqual({});
  });

  it("CM04 removing a file takes its note with it; the others keep theirs (AC-4)", async () => {
    const utils = await open({
      [CREATE]: [ticket("m1"), ticket("m3")],
      [uploaded("m1")]: accepted("m1"),
      [uploaded("m3")]: accepted("m3"),
    });
    choose(
      utils.container,
      file("a.pdf", 1_000, "application/pdf"),
      file("b.pdf", 1_000, "application/pdf"),
      file("c.pdf", 1_000, "application/pdf"),
    );
    write(utils, "b.pdf", "โน้ตของ b");
    write(utils, "c.pdf", "โน้ตของ c");

    fireEvent.click(utils.getAllByRole("button", { name: "เอาออก" })[1]);
    expect(utils.queryByLabelText("เขียนกำกับ b.pdf")).toBeNull();
    expect(note(utils, "c.pdf").value).toBe("โน้ตของ c");
    send(utils);

    await waitFor(() => expect(utils.api.count(uploaded("m3"))).toBe(1));
    expect(bodyOf(utils.api, "m1")).toEqual({});
    expect(bodyOf(utils.api, "m3")).toEqual({ user_note: "โน้ตของ c" });
  });

  it("CM04 while sending, every note box is locked and keeps its text (AC-5)", async () => {
    const slow = pending();
    const utils = await open({ [CREATE]: [slow.handler], [uploaded("m1")]: accepted("m1") });
    choose(utils.container, file("a.pdf", 1_000, "application/pdf"), file("b.pdf", 1_000, "application/pdf"));
    write(utils, "a.pdf", "โน้ตของ a");

    send(utils);

    await waitFor(() => expect(note(utils, "a.pdf").disabled).toBe(true));
    expect(note(utils, "a.pdf").value).toBe("โน้ตของ a");
    expect(note(utils, "b.pdf").disabled).toBe(true);
    await slow.release(json({ error: { code: "x", message: "x" } }, 503));
  });

  // Changed 2 Dec (self-review · May ok): the resend announces the same stored file (m1) with the new
  // note instead of uploading the file again (material-note.md §2.2).
  it("CM04 a refused note says why; the failed row's note can be fixed and sent again (AC-5, AC-6)", async () => {
    const utils = await open({
      [CREATE]: [ticket("m1")],
      [uploaded("m1")]: [apiError(422, "validation_error"), accepted("m1")],
    });
    choose(utils.container, file("a.pdf", 1_000, "application/pdf"));
    write(utils, "a.pdf", "ยาวมาก");

    send(utils);

    expect(await utils.findByText(REFUSED)).toBeTruthy();
    expect(note(utils, "a.pdf").disabled).toBe(false);
    write(utils, "a.pdf", "สั้นลง");
    send(utils);

    await waitFor(() => expect(utils.api.count(uploaded("m1"))).toBe(2));
    expect(utils.api.count(CREATE)).toBe(1);
    const resend = utils.api.calls.filter((c) => c.key === uploaded("m1"))[1];
    expect(JSON.parse(String(resend.init.body))).toEqual({ user_note: "สั้นลง" });
  });

  it("CM04 a 422 on a file with no note keeps the old message (AC-6)", async () => {
    const utils = await open({ [CREATE]: [ticket("m1")], [uploaded("m1")]: apiError(422, "validation_error") });
    choose(utils.container, file("a.pdf", 1_000, "application/pdf"));

    send(utils);

    expect(await utils.findByText("อัปโหลดไม่สำเร็จ")).toBeTruthy();
    expect(utils.queryByText(REFUSED)).toBeNull();
  });
});
