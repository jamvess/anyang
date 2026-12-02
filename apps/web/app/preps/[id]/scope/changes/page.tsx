import { Suspense } from "react";
import { ScopeChangesRoute } from "@/components/scope/ScopeChangesRoute";
import { changesStrings as t } from "@/components/scope/changesStrings";

type Params = Promise<{ id: string }>;

// S14 change summary (spec: specs/features/scope/scope-chat-web.md §2.5), loaded in the browser like S12.
export default function ScopeChangesPage({ params }: { params: Params }) {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-zinc-600">{t.loading}</p>}>
      <Changes params={params} />
    </Suspense>
  );
}

async function Changes({ params }: { params: Params }) {
  const { id } = await params;
  return <ScopeChangesRoute prepId={id} />;
}
