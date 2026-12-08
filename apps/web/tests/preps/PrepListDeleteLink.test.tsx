import { cleanup, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PrepList } from "@/components/preps/PrepList";

// Spec: specs/features/platform/delete-account.md §2.1 · AC-1 (UM-10).
// The home page links to the delete account page at the bottom, not in the header (#182 owns the header).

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

describe("home page", () => {
  it("UM10 links to the delete account page after the list, outside the header (AC-1)", async () => {
    const utils = render(<PrepList />);
    await waitFor(() => expect(utils.queryByText("กำลังโหลด…")).toBeNull());

    const link = utils.getByRole("link", { name: "ลบบัญชี" });
    expect(link.getAttribute("href")).toBe("/settings/delete-account");
    expect(link.closest("header")).toBeNull();
  });
});
