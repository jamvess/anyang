import { Suspense } from "react";
import { CrewDescribeRoute } from "@/components/onboarding/CrewRoutes";
import { onboardingStrings as t } from "@/components/onboarding/strings";

type SearchParams = Promise<{ tutor?: string | string[]; buddy?: string | string[] }>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

// S05 · describe the tutor and the buddy (spec: specs/features/platform/onboarding-crew.md §2.2).
export default function CrewCustomPage({ searchParams }: { searchParams: SearchParams }) {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-zinc-600">{t.loading}</p>}>
      <Custom searchParams={searchParams} />
    </Suspense>
  );
}

async function Custom({ searchParams }: { searchParams: SearchParams }) {
  const query = await searchParams;
  return <CrewDescribeRoute tutor={one(query.tutor)} buddy={one(query.buddy)} />;
}
