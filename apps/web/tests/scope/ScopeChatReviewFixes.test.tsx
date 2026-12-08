import { Activity } from "react";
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
  CHAT,
  CONFIRM,
  PREP,
  SCOPE,
  W,
  apiError,
  changeLine,
  done,
  ev,
  json,
  messages,
  mockApi,
  openStream,
  patch,
  rowIds,
  settle,
  sseResponse,
  tagOf,
  token,
  type Handler,
} from "./scopeChatHelpers";

// Self-review fixes of PR #191 (specs/features/scope/scope-chat-web.md). New tests; the reviewed ones are unchanged.

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-8" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const draft = () => json(scopeFixture);

async function openEdit(routes: Record<string, Handler | Handler[]>) {
  const api = mockApi({ [SCOPE]: draft, ...routes });
  const navigate = vi.fn();
  const utils = render(<ScopeReview prepId={PREP} navigate={navigate} />);
  await waitFor(() => expect(utils.queryByText("กำลังโหลดขอบเขต…")).toBeNull());
  await act(async () => void fireEvent.click(utils.getByRole("button", { name: W.edit })));
  return { ...utils, api, navigate };
}

type Utils = Awaited<ReturnType<typeof openEdit>>;
const box = (u: Utils) => u.getByRole("textbox", { name: W.input }) as HTMLTextAreaElement;
const sendBtn = (u: Utils) => u.getByRole("button", { name: W.send }) as HTMLButtonElement;

async function send(u: Utils, text: string) {
  await act(async () => void fireEvent.change(box(u), { target: { value: text } }));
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

describe("S13 self-review fixes", () => {
  it("SM07 a reload that went out before a newer patch does not undo it", async () => {
    let releaseGet!: (r: Response) => void;
    const u = await openEdit({
      [SCOPE]: [draft, () => new Promise<Response>((r) => (releaseGet = r))],
      [CHAT]: [
        () => sseResponse(patch("t99", { name: "ไม่ครบ" }) + token("โอเค") + done),
        () => sseResponse(patch("t7", { stars: 3, reason: "x" }) + token("โอเค") + done),
      ],
    });

    await send(u, "ข้อแรก"); // unknown partial patch → a quiet reload goes out
    await send(u, "ข้อสอง"); // t7 → 3 while that reload is pending
    expect(tagOf(u.container, "t7")?.textContent).toContain("สำคัญมาก");

    await act(async () => releaseGet(json(scopeFixture))); // the old list: t7 is 2
    await settle();

    expect(tagOf(u.container, "t7")?.textContent).toContain("สำคัญมาก");
  });

  it("SM06 a stream cut after a patch with no reply says the tutor cannot answer", async () => {
    const stream = openStream();
    const u = await openEdit({ [CHAT]: () => stream.response });

    await send(u, "การจัดกลุ่มเน้นมาก");
    await stream.push(patch("t7", { stars: 3, reason: "x" }));
    await stream.close();
    await settle();

    expect(tagOf(u.container, "t7")?.textContent).toContain("สำคัญมาก");
    expect(messages(u.container).at(-1)).toEqual(["tutor", W.aiDown]);
  });

  it("SM06 a refused send keeps what the user typed meanwhile", async () => {
    let release!: (r: Response) => void;
    const u = await openEdit({ [CHAT]: () => new Promise<Response>((r) => (release = r)) });

    await send(u, "ข้อความแรก");
    await act(async () => void fireEvent.change(box(u), { target: { value: "พิมพ์ใหม่" } }));
    await act(async () => release(json({ error: { code: "rate_limited", message: "x" } }, 429)));
    await settle();

    expect(box(u).value).toBe("พิมพ์ใหม่");
    expect(u.getByRole("alert").textContent).toContain(W.rateLimited);
  });

  it("SM06 on 401 the send button stays locked while the page leaves for login", async () => {
    const u = await openEdit({ [CHAT]: () => json({ error: { code: "unauthorized", message: "x" } }, 401) });

    await send(u, "การจัดกลุ่มเน้นมาก");

    expect(toLogin).toHaveBeenCalled();
    expect(sendBtn(u).disabled).toBe(true);
  });

  it("SM06 โหลดใหม่ clears the not-ready alert once the scope loads, and keeps it when still not ready", async () => {
    const u = await openEdit({
      [CHAT]: apiError(409, "scope_not_ready"),
      [SCOPE]: [draft, apiError(409, "scope_not_ready"), draft],
    });
    await send(u, "การจัดกลุ่มเน้นมาก");

    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.reload })));
    await settle();
    expect(u.getByRole("alert").textContent).toContain(W.notReady);

    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.reload })));
    await settle();
    expect(u.queryByRole("alert")).toBeNull();
  });

  it("SM08 after แก้เสร็จแล้ว the chat starts empty again with no just-now lines", async () => {
    const u = await openEdit({ [CHAT]: () => sseResponse(patch("t7", { stars: 3, reason: "x" }) + token("โอเค") + done) });
    await send(u, "การจัดกลุ่มเน้นมาก");
    expect(changeLine(u.container, "t7")).not.toBeNull();

    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.finish })));

    expect(u.navigate).toHaveBeenCalledWith(`/preps/${PREP}/scope/changes`);
    // The edit mode closed (second self-review): open it again to see the chat.
    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.edit })));
    expect(messages(u.container)).toEqual([["tutor", W.greeting]]);
    expect(changeLine(u.container, "t7")).toBeNull();
  });

  it("SM06 questions that match no topic stay in view while chatting", async () => {
    const u = await openEdit({});

    expect(u.getByRole("region", { name: /ข้อสอบที่ไม่เข้าหัวข้อไหน/ })).toBeTruthy();
  });
});

describe("S14 self-review fixes", () => {
  function openIn(routes: Record<string, Handler | Handler[]>) {
    const api = mockApi(routes);
    const navigate = vi.fn();
    const page = (mode: "visible" | "hidden") => (
      <Activity mode={mode}>
        <ScopeChanges prepId={PREP} navigate={navigate} />
      </Activity>
    );
    const utils = render(page("visible"));
    const hideAndShow = () => {
      utils.rerender(page("hidden"));
      utils.rerender(page("visible"));
    };
    return { ...utils, api, navigate, hideAndShow };
  }

  it("SM08 a failed refresh of a page shown again keeps the summary", async () => {
    const u = openIn({
      [SCOPE]: [draft, draft],
      [CHANGES]: [() => json(changesFixture), apiError(503, "db_unavailable")],
    });
    await u.findByText("สรุปสิ่งที่แก้ไป");

    u.hideAndShow();
    await settle();

    expect(u.queryByText("โหลดสรุปไม่สำเร็จ")).toBeNull();
    expect(u.container.querySelectorAll("[data-change-id]")).toHaveLength(2);
  });

  it("SM08 a confirm error of an earlier visit is gone when the page is shown again", async () => {
    const u = openIn({
      [SCOPE]: [draft, draft],
      [CHANGES]: [() => json(changesFixture), () => json(changesFixture)],
      [CONFIRM]: apiError(503, "db_unavailable"),
    });
    const confirm = await u.findByRole("button", { name: "ยืนยัน แล้วเริ่มติว" });
    await act(async () => void fireEvent.click(confirm));
    await settle();
    expect(u.getByRole("alert")).toBeTruthy();

    u.hideAndShow();
    await settle();

    expect(u.queryByRole("alert")).toBeNull();
  });
});

// Second self-review of PR #191 (8 Dec). New tests; the reviewed ones are unchanged.
describe("S13 second self-review fixes", () => {
  function openActivity(routes: Record<string, Handler | Handler[]>, startEditing = false) {
    const api = mockApi({ [SCOPE]: draft, ...routes });
    const navigate = vi.fn();
    const page = (mode: "visible" | "hidden", edit: boolean) => (
      <Activity mode={mode}>
        <ScopeReview prepId={PREP} navigate={navigate} startEditing={edit} />
      </Activity>
    );
    const utils = render(page("visible", startEditing));
    const hideAndShow = (edit: boolean) => {
      utils.rerender(page("hidden", edit));
      utils.rerender(page("visible", edit));
    };
    return { ...utils, api, navigate, hideAndShow };
  }

  it("SM08 after แก้เสร็จแล้ว the page shown again at the plain URL is S12", async () => {
    const u = openActivity({}, true);
    await u.findByRole("button", { name: W.finish });

    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.finish })));
    u.hideAndShow(false);
    await settle();

    expect(u.queryByRole("textbox", { name: W.input })).toBeNull();
    expect(u.getByRole("button", { name: W.confirm })).toBeTruthy();
  });

  it("SM06 opened with ?edit=1 then shown again without it is S12", async () => {
    const u = openActivity({ [SCOPE]: [draft, draft] }, true);
    await u.findByRole("button", { name: W.finish });

    u.hideAndShow(false);
    await settle();

    expect(u.queryByRole("textbox", { name: W.input })).toBeNull();
    expect(u.getByRole("button", { name: W.confirm })).toBeTruthy();
  });

  it("SM07 a GET of the page shown again does not undo a patch that came after it went out", async () => {
    const stream = openStream();
    let releaseGet!: (r: Response) => void;
    const u = openActivity({
      [SCOPE]: [draft, () => new Promise<Response>((r) => (releaseGet = r))],
      [CHAT]: () => stream.response,
    });
    const edit = await u.findByRole("button", { name: W.edit }); // never inside act (hangs)
    await act(async () => void fireEvent.click(edit));
    const input = u.getByRole("textbox", { name: W.input });
    await act(async () => void fireEvent.change(input, { target: { value: "การจัดกลุ่มเน้นมาก" } }));
    await act(async () => void fireEvent.click(u.getByRole("button", { name: W.send })));
    await settle();

    u.hideAndShow(false); // the page is shown again: its GET goes out while the reply streams
    await settle();
    await stream.push(patch("t7", { stars: 3, reason: "x" }));
    await act(async () => releaseGet(json(scopeFixture))); // read before the patch: t7 is 2
    await settle();

    expect(tagOf(u.container, "t7")?.textContent).toContain("สำคัญมาก");
  });

  it("SM07 a topic moved down sorts after the topic that still has its new number", async () => {
    const u = await openEdit({ [CHAT]: () => sseResponse(patch("t1", { order: 3 }) + token("โอเค") + done) });

    await send(u, "ย้ายข้อ 1 ไปข้อ 3");

    expect(rowIds(u.container).slice(0, 3)).toEqual(["t2", "t3", "t1"]);
  });

  it("SM06 tutor text after an error event is not glued to the cannot-answer message", async () => {
    const u = await openEdit({
      [CHAT]: () => sseResponse(ev("error", { code: "ai_unavailable", message: "x" }) + token("ลองใหม่") + done),
    });

    await send(u, "การจัดกลุ่มเน้นมาก");

    expect(messages(u.container).at(-1)).toEqual(["tutor", W.aiDown]);
  });
});
