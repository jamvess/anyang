import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProgressPage } from "@/components/materials/ProgressPage";
import { API, PREP, json, mockApi } from "./helpers";

// Self-review of PR #169 (ingestion-retry.md §2.1): a "ลองใหม่ไม่สำเร็จ" message does not come back
// under a button the user has not pressed again, after the file recovered some other way.

const timing = vi.hoisted(() => ({ pollMs: 20 }));
vi.mock("@/components/materials/poll", () => ({
  get POLL_MS() {
    return timing.pollMs;
  },
}));

const INGESTION = `GET /exam-preps/${PREP}/ingestion`;
const file = (status: "failed" | "running") => ({
  material_id: "m1",
  file_name: "scan.pdf",
  status,
  detail: null,
  error: status === "failed" ? "อ่านไฟล์นี้ไม่สำเร็จ ลองใหม่ได้" : null,
});
const view = (status: "failed" | "running") =>
  json({
    scope_ready: false,
    files: [file(status)],
    steps: [
      { label: "อ่านสิ่งที่คุณเขียนกำกับไว้", status: status === "failed" ? "failed" : "running" },
      { label: "หาหัวข้อและลำดับการเรียน", status: "pending" },
    ],
  });

beforeEach(() => vi.stubEnv("NEXT_PUBLIC_API_URL", API));
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ProgressPage · retry message", () => {
  it("CM07 a refused retry's message is dropped once the file is no longer failed, and does not come back", async () => {
    // The test moves the file between states itself, so the result does not depend on timing.
    let phase: "failed" | "running" = "failed";
    mockApi({
      [INGESTION]: () => view(phase),
      "POST /materials/m1/retry": () => json({ error: { code: "db_unavailable", message: "x" } }, 503),
    });
    const utils = render(<ProgressPage prepId={PREP} navigate={vi.fn()} />);

    fireEvent.click(await utils.findByRole("button", { name: "ลองอ่าน scan.pdf ใหม่" }));
    expect((await utils.findByRole("alert")).textContent).toContain("ลองใหม่ไม่สำเร็จ ลองอีกครั้งได้");

    phase = "running"; // recovered another way (another tab)
    await waitFor(() => expect(utils.queryByRole("button", { name: "ลองอ่าน scan.pdf ใหม่" })).toBeNull());
    phase = "failed"; // and failed again later
    await waitFor(() => expect(utils.queryByRole("button", { name: "ลองอ่าน scan.pdf ใหม่" })).toBeTruthy());
    await act(async () => new Promise((r) => setTimeout(r, 100)));
    expect(utils.queryByText("ลองใหม่ไม่สำเร็จ ลองอีกครั้งได้")).toBeNull();
  });
});
