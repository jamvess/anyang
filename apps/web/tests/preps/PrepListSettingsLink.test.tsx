import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PrepList } from "@/components/preps/PrepList";

// Spec: specs/features/platform/settings-page.md §2.2 · AC-12 (prep-list-page.md §2.1 item 6).
// A new file, so the reviewed PrepList.test.tsx stays as it is.

const API = "http://api.test";

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("[]", { status: 200, headers: { "Content-Type": "application/json" } })),
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("PrepList header", () => {
  it("UM09 has a settings link to /settings before the logout link (AC-12)", async () => {
    const utils = render(<PrepList />);
    await utils.findByText("ยังไม่มีการเตรียมสอบ");

    const settings = utils.getByRole("link", { name: "ตั้งค่า" });
    const logout = utils.getByRole("link", { name: "ออกจากระบบ" });
    expect(settings.getAttribute("href")).toBe("/settings");
    expect(logout.getAttribute("href")).toBe("/logout");
    expect(settings.compareDocumentPosition(logout) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(settings.closest("header")).toBe(logout.closest("header"));
  });
});
