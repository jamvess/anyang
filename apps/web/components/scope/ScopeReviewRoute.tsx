"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { ScopeReview } from "./ScopeReview";

/** ScopeReview with the app router; tests render ScopeReview with their own `navigate`.
 * `?edit=1` opens the chat edit (scope-chat-web.md §2.5 item 6). */
export function ScopeReviewRoute({ prepId }: { prepId: string }) {
  const router = useRouter();
  const startEditing = useSearchParams().get("edit") === "1";
  return <ScopeReview prepId={prepId} navigate={(href) => router.push(href)} startEditing={startEditing} />;
}
