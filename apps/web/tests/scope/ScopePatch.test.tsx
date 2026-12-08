import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScopeReview } from "@/components/scope/ScopeReview";
import scopeFixture from "../fixtures/scope/scope-s12.json";
import {
  API,
  CHAT,
  PREP,
  SCOPE,
  W,
  changeLine,
  done,
  item,
  json,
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

// Spec: specs/features/scope/scope-chat-web.md §2.3 · AC-9 to AC-15, AC-33 (SM-07).
// Fixture topics (wireframe S12): t1 ★2, t2 ★3, t3 ★3, t5 ★3, t7 ★2 "การจัดกลุ่ม", t9 ★1 "กำลังสาม"
// (`stars` of GET /scope and of scope_patch is importance 0–3, shown as a tag · self-rating-web.md §2.1).

vi.mock("@/lib/supabase", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({ data: { session: { access_token: "t-8" } }, error: null }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

type Topic = (typeof scopeFixture.topics)[number];
const draft = () => json(scopeFixture);
const withTopics = (topics: Topic[]) => () => json({ ...scopeFixture, topics });

async function openEdit(routes: Record<string, Handler | Handler[]>) {
  const api = mockApi({ [SCOPE]: draft, ...routes });
  const utils = render(<ScopeReview prepId={PREP} navigate={vi.fn()} />);
  await waitFor(() => expect(utils.queryByText("กำลังโหลดขอบเขต…")).toBeNull());
  await act(async () => void fireEvent.click(utils.getByRole("button", { name: W.edit })));
  return { ...utils, api };
}

type Utils = Awaited<ReturnType<typeof openEdit>>;

async function send(u: Utils, text: string) {
  await act(async () =>
    void fireEvent.change(u.getByRole("textbox", { name: W.input }), { target: { value: text } }),
  );
  await act(async () => void fireEvent.click(u.getByRole("button", { name: W.send })));
  await settle();
}

const reply = (...events: string[]) => () => sseResponse([...events, token("โอเค"), done].join(""));

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("scope_patch updates the list at once (SM-07)", () => {
  // AC-9
  it("SM07 importance 2 → 3 changes the tag before done, with a just-now line, and nothing else", async () => {
    const stream = openStream();
    const u = await openEdit({ [CHAT]: () => stream.response });
    const otherTags = ["t1", "t2", "t3", "t5", "t9"].map((id) => tagOf(u.container, id)?.textContent);

    await send(u, "การจัดกลุ่มอาจารย์เน้นมาก");
    await stream.push(patch("t7", { stars: 3, reason: "คุณบอกว่าอาจารย์เน้นมาก" }));

    // before done
    expect(tagOf(u.container, "t7")?.textContent).toContain("สำคัญมาก");
    const line = changeLine(u.container, "t7")!.textContent!;
    expect(line).toContain("สำคัญปานกลาง → สำคัญมาก");
    expect(line).toContain(W.justNow);
    expect(item(u.container, "t7").textContent).toContain("คุณบอกว่าอาจารย์เน้นมาก");
    expect(["t1", "t2", "t3", "t5", "t9"].map((id) => tagOf(u.container, id)?.textContent)).toEqual(otherTags);
    expect(["t1", "t2", "t3", "t5", "t9"].map((id) => changeLine(u.container, id))).toEqual([null, null, null, null, null]);

    await stream.push(token("โอเค") + done);
    await stream.close();
  });

  // AC-10
  it("SM07 stars 0 excludes the topic: tag ตัดออก, no importance tag, moved to the end", async () => {
    const u = await openEdit({ [CHAT]: reply(patch("t2", { stars: 0, reason: "ตัดออก" })) });

    await send(u, "ดึงตัวประกอบร่วมไม่ต้องเรียน");

    expect(tagOf(u.container, "t2")).toBeNull();
    expect(item(u.container, "t2").textContent).toContain("ตัดออก");
    expect(rowIds(u.container).at(-1)).toBe("t2");
    expect(changeLine(u.container, "t2")!.textContent).toContain("สำคัญมาก → ตัดออก");
  });

  // AC-11
  it("SM07 a new name replaces the old one, with the old name in the line", async () => {
    const u = await openEdit({ [CHAT]: reply(patch("t1", { name: "ลิมิต" })) });

    await send(u, "เปลี่ยนชื่อหัวข้อแรกเป็นลิมิต");

    expect(item(u.container, "t1").querySelector("[data-topic-name]")!.textContent).toContain("ลิมิต");
    expect(changeLine(u.container, "t1")!.textContent).toContain("ชื่อเดิม: คูณพหุนาม");
  });

  // AC-12
  it("SM07 order patches re-sort the list by order", async () => {
    const three = scopeFixture.topics.slice(0, 3).map((t, i) => ({ ...t, order: i + 1 }));
    const u = await openEdit({
      [SCOPE]: withTopics(three),
      [CHAT]: reply(patch("t3", { order: 1 }), patch("t1", { order: 2 }), patch("t2", { order: 3 })),
    });
    expect(rowIds(u.container)).toEqual(["t1", "t2", "t3"]);

    await send(u, "เอาผลต่างกำลังสองขึ้นก่อน");

    expect(rowIds(u.container)).toEqual(["t3", "t1", "t2"]);
    expect(changeLine(u.container, "t3")!.textContent).toContain("ย้ายจากข้อ 3 → 1");
  });

  // AC-13
  it("SM07 a patch with every field for an unknown topic is a new row marked outside the documents", async () => {
    const u = await openEdit({
      [CHAT]: reply(
        patch("t10", {
          order: 10,
          name: "หาค่า x จากสมการกำลังสอง",
          stars: 2,
          reason: "คุณปรับเอง",
          source_label: "",
          origin: "user",
        }),
      ),
    });

    await send(u, "เพิ่มเรื่องหาค่า x");

    expect(rowIds(u.container)).toContain("t10");
    expect(item(u.container, "t10").textContent).toContain("หาค่า x จากสมการกำลังสอง");
    expect(item(u.container, "t10").textContent).toContain("นอกเอกสาร");
    expect(tagOf(u.container, "t10")?.textContent).toContain("สำคัญปานกลาง");
    expect(changeLine(u.container, "t10")!.textContent).toContain("เพิ่มเมื่อสักครู่");
  });

  // AC-14
  it("SM07 a partial patch for an unknown topic makes no row and reloads the scope after done", async () => {
    const t10 = { ...scopeFixture.topics[0], id: "t10", order: 10, name: "หัวข้อจาก GET ใหม่", origin: "user" };
    const stream = openStream();
    const u = await openEdit({
      [SCOPE]: [draft, withTopics([...scopeFixture.topics, t10] as Topic[])],
      [CHAT]: () => stream.response,
    });

    await send(u, "เพิ่มหัวข้อ");
    await stream.push(patch("t10", { name: "หัวข้อจาก GET ใหม่" }));
    expect(rowIds(u.container)).not.toContain("t10");
    expect(u.api.count(SCOPE)).toBe(1);

    await stream.push(token("โอเค") + done);
    await stream.close();
    await settle();

    expect(u.api.count(SCOPE)).toBe(2);
    await waitFor(() => expect(rowIds(u.container)).toContain("t10"));
    // the chat stays open after the reload
    expect(u.getByRole("textbox", { name: W.input })).toBeTruthy();
  });

  // AC-15
  it("SM07 a topic changed twice shows the value before the last patch", async () => {
    const u = await openEdit({
      [CHAT]: [reply(patch("t7", { stars: 3, reason: "a" })), reply(patch("t7", { stars: 1, reason: "b" }))],
    });

    await send(u, "การจัดกลุ่มเน้นมาก");
    await send(u, "เอ๊ะ ไม่ใช่ ไม่ค่อยออก");

    expect(changeLine(u.container, "t7")!.textContent).toContain("สำคัญมาก → สำคัญน้อย");
  });
});

describe("no logic in the page (AC-33)", () => {
  it("SM07 an order patch does not change the tag", async () => {
    const u = await openEdit({ [CHAT]: reply(patch("t9", { order: 1 })) });

    await send(u, "เอากำลังสามขึ้นก่อน");

    expect(rowIds(u.container)[0]).toBe("t9");
    expect(tagOf(u.container, "t9")?.textContent).toContain("สำคัญน้อย");
  });

  it("SM07 an importance patch does not change the order", async () => {
    const u = await openEdit({ [CHAT]: reply(patch("t9", { stars: 3, reason: "x" })) });
    const before = rowIds(u.container);

    await send(u, "กำลังสามออกบ่อย");

    expect(rowIds(u.container)).toEqual(before);
    expect(tagOf(u.container, "t9")?.textContent).toContain("สำคัญมาก");
  });
});
