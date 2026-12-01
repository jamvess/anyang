import { Suspense } from "react";
import { CrewPickerRoute } from "@/components/onboarding/CrewRoutes";
import { onboardingStrings as t } from "@/components/onboarding/strings";

type SearchParams = Promise<{ tutor?: string | string[]; buddy?: string | string[] }>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

// S04 · choose the tutor and the buddy (spec: specs/features/platform/onboarding-crew.md §2.1).
// The query is request data, so it is read inside Suspense (Next.js prerendering).
export default function CrewPage({ searchParams }: { searchParams: SearchParams }) {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-zinc-600">{t.loading}</p>}>
      <Crew searchParams={searchParams} />
    </Suspense>
  );
}

async function Crew({ searchParams }: { searchParams: SearchParams }) {
  const query = await searchParams;
  return <CrewPickerRoute tutor={one(query.tutor)} buddy={one(query.buddy)} />;
}
