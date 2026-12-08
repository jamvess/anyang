"use client";

import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { components } from "@/lib/api";
import { apiFetch } from "@/lib/auth";
import { ApiError, errorCode, getJSON, isAuthRedirect } from "./api";
import { POLL_MS } from "./poll";
import { materialStrings as t } from "./strings";

// Spec: specs/features/exam-prep/upload-page.md §2.1 · wireframe S09, S10 · api.md v1.10 + v1.13.
// Kinds and confidence come from the API; this page only shows them (apps/web/CLAUDE.md).

type Material = components["schemas"]["Material"];
type Ticket = components["schemas"]["MaterialUploadTicket"];

/** What the file picker offers; the API decides (api.md v1.10 · `unsupported_type`). */
const ACCEPT = ".pdf,image/*,.heic,.pptx,.docx";
/** api.md v1.13: 1 MB = 1,048,576 bytes. */
const BYTES_PER_MB = 1024 * 1024;

// `note`: what the user wrote on the file (CM-04 · material-note.md §2.1).
// `materialId`: set when the file is already in Storage but its note was refused, so a resend only
// announces it again with the new note instead of uploading the file twice (material-note.md §2.2).
type Row = {
  key: number;
  file: File;
  note: string;
  state: "waiting" | "sending" | "sent" | "failed";
  error?: string;
  materialId?: string;
};
type Phase = { kind: "loading" } | { kind: "notFound" } | { kind: "failed" } | { kind: "files" } | { kind: "kinds" };
/** The result of sending one file: done, refused with a message, or a 401 (login is on its way). */
type Sent = { ok: true } | { ok: false; error: string; materialId?: string } | { auth: true };

function size(bytes: number): string {
  return bytes < BYTES_PER_MB ? t.kb(Math.round(bytes / 1024)) : t.mb((bytes / BYTES_PER_MB).toFixed(1));
}

const waiting = (m: Material) => !m.kind_confirmed && m.status === "uploaded";

type Kind = NonNullable<Material["kind"]>;
/** The five kinds of the API's enum, in the order the choices show (material-kind-edit.md §2 item 2). */
const KINDS: Kind[] = ["sheet", "slides", "past_exam", "notes", "other"];

export function UploadPage({ prepId, navigate }: { prepId: string; navigate: (href: string) => void }) {
  const [phase, setPhase] = useState<Phase>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [rows, setRows] = useState<Row[]>([]);
  const [sending, setSending] = useState(false);
  // Kinds the user picked, by file id: kept across polls and a 409 reload (material-kind-edit.md §2 items 6, 7).
  const [picked, setPicked] = useState<Record<string, Kind>>({});
  const [editingKind, setEditingKind] = useState<Set<string>>(new Set());
  // null: not read for this step yet (after a send, or after a 409), so the kinds step asks at once
  // and shows no final state meanwhile (self-review PR #142).
  const [materials, setMaterialsState] = useState<Material[] | null>(null);
  const materialsRef = useRef<Material[] | null>(null);
  const setMaterials = (list: Material[] | null) => {
    materialsRef.current = list;
    setMaterialsState(list);
    // A row that is not classified any more folds its choices, so they do not reopen by themselves (self-review).
    if (list) {
      const classifiedIds = new Set(list.filter((m) => m.status === "classified").map((m) => m.id));
      setEditingKind((prev) => {
        const kept = [...prev].filter((id) => classifiedIds.has(id));
        return kept.length === prev.size ? prev : new Set(kept);
      });
    }
  };
  const [round, setRound] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [confirmFailed, setConfirmFailed] = useState(false);
  const kindOf = (m: Material): Kind | null => picked[m.id] ?? m.kind;
  const toggleKindEdit = (id: string) =>
    setEditingKind((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const nextKey = useRef(0);
  // Next keeps a page it leaves hidden (React <Activity>), with its state: work that ends after the
  // user left must not move them (upload-page.md §2.3 · as CreatePrepForm).
  const visible = useRef(true);
  useLayoutEffect(() => {
    visible.current = true;
    return () => {
      visible.current = false;
    };
  }, []);

  const listPath = `/exam-preps/${prepId}/materials`;

  // Opening: files not confirmed yet → the kinds step at once (UC-02 E6), else choosing files.
  useEffect(() => {
    const controller = new AbortController();
    getJSON<Material[]>(listPath, controller.signal).then(
      (list) => {
        if (controller.signal.aborted) return;
        setMaterials(list);
        if (list.some((m) => !m.kind_confirmed)) {
          setPhase({ kind: "kinds" });
        } else {
          // Also when the page comes back after a confirm (Next's <Activity>): the files are in, so
          // choosing files starts fresh, keeping only rows not sent (self-review PR #142).
          setRows((prev) => prev.filter((r) => r.state !== "sent"));
          setPhase({ kind: "files" });
        }
      },
      (e) => {
        if (controller.signal.aborted || isAuthRedirect(e)) return;
        setPhase(e instanceof ApiError && e.status === 404 ? { kind: "notFound" } : { kind: "failed" });
      },
    );
    return () => controller.abort();
  }, [listPath, attempt]);

  // The kinds step: ask again every POLL_MS while AI has not looked at a file yet (§2.1.2 item 2).
  // A list just read by the opening load is not asked for again at once (self-review PR #142).
  const inKinds = phase.kind === "kinds";
  useEffect(() => {
    if (!inKinds) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const run = async () => {
      try {
        const list = await getJSON<Material[]>(listPath, controller.signal);
        if (controller.signal.aborted) return;
        setMaterials(list);
        if (list.some(waiting)) timer = setTimeout(run, POLL_MS);
      } catch (e) {
        if (controller.signal.aborted || isAuthRedirect(e)) return;
        timer = setTimeout(run, POLL_MS); // a failed poll is asked again
      }
    };
    const known = materialsRef.current;
    if (known === null) run();
    else if (known.some(waiting)) timer = setTimeout(run, POLL_MS);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [inKinds, listPath, round]);

  function choose(files: FileList | null) {
    if (!files) return;
    const added = [...files].map((file) => ({ key: nextKey.current++, file, note: "", state: "waiting" as const }));
    setRows((prev) => [...prev, ...added]);
  }

  const update = (key: number, change: Partial<Row>) =>
    setRows((prev) => prev.map((r) => (r.key === key ? { ...r, ...change } : r)));

  /** POST /materials/{id}/uploaded with the note (material-note.md §2.2). */
  async function announce(materialId: string, note: string): Promise<Sent> {
    const done = await apiFetch(`/materials/${materialId}/uploaded`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      // The note as typed when it has text; the API trims it and decides its rules.
      body: note.trim() ? JSON.stringify({ user_note: note }) : "{}",
    });
    if (done.status === 401) return { auth: true };
    if (done.ok) return { ok: true };
    // The API checks the stored file here too: its type and size errors are not the note's.
    const code = done.status === 422 ? await errorCode(done) : null;
    if (code === "unsupported_type") return { ok: false, error: t.unsupported };
    if (code === "file_too_large") return { ok: false, error: t.tooLarge };
    if (code !== null && note.trim()) return { ok: false, error: t.noteRefused, materialId };
    return { ok: false, error: t.uploadFailed };
  }

  async function sendOne(file: File, note: string, materialId?: string): Promise<Sent> {
    // The same type for the ticket and the PUT, so Storage keeps what the API registered.
    const contentType = file.type || "application/octet-stream";
    try {
      if (materialId) return await announce(materialId, note);
      const res = await apiFetch(listPath, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file_name: file.name, content_type: contentType, size_bytes: file.size }),
      });
      if (res.status === 401) return { auth: true };
      if (!res.ok) {
        const code = await errorCode(res);
        if (code === "unsupported_type") return { ok: false, error: t.unsupported };
        if (code === "file_too_large") return { ok: false, error: t.tooLarge };
        return { ok: false, error: t.uploadFailed };
      }
      const ticket: Ticket = await res.json();
      // The stub's URL cannot be used (as room-photo-send.md §2 item 2): skip the PUT.
      if (res.headers.get("X-Stub") !== "true") {
        // A signed URL: no Authorization, not through apiFetch.
        const put = await fetch(ticket.upload_url, {
          method: "PUT",
          headers: { "Content-Type": contentType },
          body: file,
        });
        if (!put.ok) return { ok: false, error: t.uploadFailed };
      }
      return await announce(ticket.material_id, note);
    } catch {
      return { ok: false, error: t.uploadFailed };
    }
  }

  // One file after the other, in the order of the list (§2.1.1 item 5).
  async function send() {
    if (sending) return;
    setSending(true);
    let anySent = rows.some((r) => r.state === "sent");
    let noteRefused = false;
    for (const row of rows.filter((r) => r.state !== "sent")) {
      update(row.key, { state: "sending", error: undefined });
      const result = await sendOne(row.file, row.note, row.materialId);
      if ("auth" in result) {
        update(row.key, { state: "waiting" });
        return; // the button stays disabled while apiFetch leaves for the login page
      }
      if (result.ok) {
        update(row.key, { state: "sent" });
        anySent = true;
      } else {
        update(row.key, { state: "failed", error: result.error, materialId: result.materialId });
        if (result.error === t.noteRefused) noteRefused = true;
      }
    }
    setSending(false);
    // A row whose note was refused stays here, so its note can be fixed and sent again
    // (material-note.md §2.1 item 4 · self-review): the next step has no note box.
    if (anySent && visible.current && !noteRefused) {
      setMaterials(null); // read the new files at once, nothing final until then
      setPhase({ kind: "kinds" });
    }
  }

  async function confirm(chosen: Material[]) {
    if (confirming) return;
    setConfirming(true);
    setConfirmFailed(false);
    try {
      const res = await apiFetch(`/exam-preps/${prepId}/materials/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ materials: chosen.map((m) => ({ id: m.id, kind: kindOf(m) })) }),
      });
      if (res.status === 401) return; // stays disabled until the login page loads
      setConfirming(false);
      // Pressing confirm ends the editing: open choices fold, the picks stay (material-kind-edit.md §2 item 7).
      setEditingKind(new Set());
      if (res.ok) {
        if (visible.current) navigate(`/preps/${prepId}/progress`);
        return;
      }
      // A file changed meanwhile: read the list again, no message (§2.1.2 item 5).
      if (res.status === 409 && (await errorCode(res)) === "not_classified") {
        setMaterials(null);
        setRound((n) => n + 1);
      } else {
        setConfirmFailed(true);
      }
    } catch {
      setConfirming(false);
      setConfirmFailed(true);
      setEditingKind(new Set()); // every result but 401 folds the choices (spec §2 item 8 · self-review)
    }
  }

  function startOver() {
    setRows([]);
    setMaterials(null);
    setPhase({ kind: "files" });
  }

  if (phase.kind === "loading") return <p className="p-8 text-sm text-zinc-600">{t.loading}</p>;
  if (phase.kind === "notFound") {
    return (
      <div className="p-8 text-sm">
        <p className="mb-2">{t.notFound}</p>
        <Link href="/" className="underline">
          {t.backHome}
        </Link>
      </div>
    );
  }
  if (phase.kind === "failed") {
    return (
      <div className="p-8 text-sm">
        <p className="mb-2">{t.loadFailed}</p>
        <button
          type="button"
          onClick={() => {
            setPhase({ kind: "loading" });
            setAttempt((n) => n + 1);
          }}
          className="underline"
        >
          {t.retry}
        </button>
      </div>
    );
  }

  const failedUploads = rows.filter((r) => r.state === "failed");

  if (phase.kind === "kinds") {
    const open = (materials ?? []).filter((m) => !m.kind_confirmed);
    const classified = open.filter((m) => m.status === "classified");
    // Not read yet counts as still looking: no final state, no "start over" (self-review PR #142).
    const stillLooking = materials === null || open.some(waiting);
    const noneReadable = !stillLooking && classified.length === 0;
    // A file the AI could not type must be picked first: the API takes only kinds of its enum (§2 item 4).
    const unpicked = classified.some((m) => kindOf(m) === null);
    /** The file's name, with its row number when an earlier row has the same name (AC-a11y). */
    const nameOf = (m: Material, i: number) =>
      open.slice(0, i).some((x) => x.file_name === m.file_name) ? `${m.file_name} (${i + 1})` : m.file_name;
    return (
      <main className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-8">
        <div>
          <h1 className="text-lg font-semibold">{t.kindsTitle}</h1>
          <p className="text-sm text-zinc-500">{t.kindsSubtitle}</p>
        </div>
        {materials === null && <p className="text-sm text-zinc-600">{t.loading}</p>}
        <ul className="flex flex-col gap-2">
          {open.map((m, i) => {
            const kind = kindOf(m);
            const changed = picked[m.id] !== undefined && picked[m.id] !== m.kind;
            const name = nameOf(m, i);
            const choicesOpen = m.status === "classified" && (m.kind === null || editingKind.has(m.id));
            return (
              <li key={m.id} data-material-id={m.id} className="rounded-lg border border-zinc-200 px-4 py-3 text-sm">
                <p id={`file-${m.id}`} className="font-medium">
                  {m.file_name}
                </p>
                {m.status === "uploaded" && <p className="text-zinc-500">{t.classifying}</p>}
                {m.status === "classified" && kind === null && <p className="text-amber-800">{t.kindUnknown}</p>}
                {m.status === "classified" && m.kind === null && kind !== null && (
                  <p className="text-zinc-700">
                    <span>{t.kind[kind]}</span>
                    <span className="ml-2 rounded bg-indigo-50 px-1.5 py-0.5 text-xs text-indigo-700">{t.userPicked}</span>
                  </p>
                )}
                {m.status === "classified" && m.kind !== null && (
                  <p className="flex items-center text-zinc-700">
                    <span>{t.kind[kind ?? m.kind]}</span>
                    {changed ? (
                      <span className="ml-2 rounded bg-indigo-50 px-1.5 py-0.5 text-xs text-indigo-700">{t.userPicked}</span>
                    ) : (
                      m.kind_confidence !== null && (
                        <span className="ml-2 text-xs text-zinc-500">{t.sure(Math.round(m.kind_confidence * 100))}</span>
                      )
                    )}
                    <button
                      type="button"
                      aria-label={editingKind.has(m.id) ? undefined : t.editKindLabel(name)}
                      aria-describedby={`file-${m.id}`}
                      aria-expanded={editingKind.has(m.id)}
                      aria-controls={`kinds-${m.id}`}
                      disabled={confirming}
                      onClick={() => toggleKindEdit(m.id)}
                      className="ml-auto text-xs underline disabled:opacity-40"
                    >
                      {editingKind.has(m.id) ? t.doneKind : t.editKind}
                    </button>
                  </p>
                )}
                {choicesOpen && (
                  <div id={`kinds-${m.id}`} role="radiogroup" aria-label={t.kindGroup(name)} className="mt-2 flex flex-wrap gap-2">
                    {KINDS.map((k) => (
                      <label
                        key={k}
                        className={`flex cursor-pointer items-center gap-1 rounded-full border px-3 py-1 text-xs focus-within:ring-2 focus-within:ring-indigo-400 ${kind === k ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-300"}`}
                      >
                        <input
                          type="radio"
                          name={`kind-${m.id}`}
                          value={k}
                          checked={kind === k}
                          disabled={confirming}
                          onChange={() => setPicked((prev) => ({ ...prev, [m.id]: k }))}
                          className="sr-only"
                        />
                        {t.kind[k]}
                      </label>
                    ))}
                  </div>
                )}
                {m.status === "failed" && <p className="text-red-700">{m.error ?? t.unreadable}</p>}
              </li>
            );
          })}
          {failedUploads.map((r) => (
            <li key={`upload-${r.key}`} className="rounded-lg border border-zinc-200 px-4 py-3 text-sm">
              <p className="font-medium">{r.file.name}</p>
              <p className="text-red-700">{r.error}</p>
            </li>
          ))}
        </ul>
        {noneReadable ? (
          <div className="flex flex-col items-start gap-2 text-sm">
            <p>{t.noneReadable}</p>
            <button type="button" onClick={startOver} className="underline">
              {t.startOver}
            </button>
          </div>
        ) : (
          <div>
            <button
              type="button"
              disabled={stillLooking || classified.length === 0 || unpicked || confirming}
              onClick={() => confirm(classified)}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm text-white disabled:opacity-40"
            >
              {t.confirm}
            </button>
            {confirmFailed && (
              <p role="alert" className="mt-1 text-xs text-red-700">
                {t.confirmFailed}
              </p>
            )}
          </div>
        )}
      </main>
    );
  }

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-8">
      <div>
        <h1 className="text-lg font-semibold">{t.uploadTitle}</h1>
        <p className="text-sm text-zinc-500">{t.uploadSubtitle}</p>
        <p className="text-sm text-zinc-500">{t.noteIntro}</p>
      </div>
      <label className="flex flex-col gap-1 text-sm text-zinc-700">
        {t.choose}
        <input
          type="file"
          multiple
          accept={ACCEPT}
          disabled={sending}
          onChange={(e) => {
            choose(e.target.files);
            e.target.value = ""; // the same file can be chosen again
          }}
          className="text-sm"
        />
      </label>
      <ul className="flex flex-col gap-2">
        {rows.map((r, i) => (
          <li
            key={r.key}
            data-file-row
            className="flex flex-col gap-2 rounded-lg border border-zinc-200 px-4 py-2 text-sm"
          >
            <div className="flex items-center justify-between gap-3">
              <span className="min-w-0">
                <span className="font-medium">{r.file.name}</span>
                <span className="ml-2 text-xs text-zinc-500">{size(r.file.size)}</span>
                {r.state === "sending" && <span className="ml-2 text-xs text-zinc-500">{t.uploading}</span>}
                {r.state === "sent" && <span className="ml-2 text-xs text-zinc-500">{t.uploaded}</span>}
                {r.state === "failed" && <span className="ml-2 text-xs text-red-700">{r.error}</span>}
              </span>
              {r.state !== "sent" && (
                <button
                  type="button"
                  disabled={sending}
                  onClick={() => setRows((prev) => prev.filter((x) => x.key !== r.key))}
                  className="text-xs underline disabled:opacity-40"
                >
                  {t.remove}
                </button>
              )}
            </div>
            <textarea
              aria-label={
                rows.filter((x) => x.file.name === r.file.name).length > 1
                  ? t.noteLabel(`${r.file.name} (${i + 1})`)
                  : t.noteLabel(r.file.name)
              }
              placeholder={t.notePlaceholder}
              rows={2}
              value={r.note}
              disabled={sending || r.state === "sent"}
              onChange={(e) => update(r.key, { note: e.target.value })}
              className="rounded-md border border-zinc-300 px-2 py-1 text-sm disabled:bg-zinc-50"
            />
          </li>
        ))}
      </ul>
      <div className="flex items-center gap-4">
        <button
          type="button"
          disabled={sending || !rows.some((r) => r.state !== "sent")}
          onClick={send}
          className="rounded-lg bg-zinc-900 px-4 py-2 text-sm text-white disabled:opacity-40"
        >
          {t.send}
        </button>
        <Link href="/" className="text-sm text-zinc-600 underline">
          {t.back}
        </Link>
      </div>
    </main>
  );
}
