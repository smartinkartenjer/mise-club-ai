"use client";

import { Loading } from "@/components/loading";
import { useStaffApi } from "@/lib/api";
import { timeLabel } from "@/lib/format";

type Run = { suite: string; version: string; score: number; passed: boolean; details: Record<string, unknown>; cost_usd: number; at: string };

export default function EvalsPage() {
  const { data } = useStaffApi<{ runs: Run[]; review_log: string }>("/api/staff/evals");
  if (!data) return <Loading />;
  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-8 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3rem)]">Evals &amp; code reviews</h1>
      <p className="mt-1 mb-6 max-w-[72ch] text-stone">
        Every AI feature has a test set with known good answers. A change that drops a score fails the build. A nightly agent reviews the
        day&apos;s code changes and writes its findings to a log.
      </p>
      <section className="mb-10 overflow-x-auto rounded-md border border-line bg-surface">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-stone">
              <th className="px-4 py-2.5 font-medium">When</th>
              <th className="px-3 py-2.5 font-medium">Test</th>
              <th className="px-3 py-2.5 font-medium">Version</th>
              <th className="px-3 py-2.5 text-right font-medium">Score</th>
              <th className="px-3 py-2.5 font-medium">Result</th>
              <th className="px-4 py-2.5 font-medium">Headline</th>
            </tr>
          </thead>
          <tbody>
            {data.runs.map((r, i) => (
              <tr key={i} className="border-b border-line last:border-0">
                <td className="px-4 py-2.5 whitespace-nowrap">{timeLabel(r.at)}</td>
                <td className="px-3 py-2.5">{r.suite}</td>
                <td className="px-3 py-2.5">{r.version}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">{Math.round(r.score * 100)}%</td>
                <td className={`px-3 py-2.5 font-medium ${r.passed ? "text-green" : "text-tomato-dark"}`}>{r.passed ? "Pass" : "Fail"}</td>
                <td className="px-4 py-2.5 text-stone">{String(r.details?.headline ?? "")}</td>
              </tr>
            ))}
            {data.runs.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-4 text-stone">
                  No eval runs yet. Run <code>make evals</code> in v2/.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
      <h2 className="mb-3 text-2xl">Nightly code review log</h2>
      {data.review_log ? (
        <pre className="max-h-[60vh] overflow-auto rounded-md border border-line bg-surface p-4 text-sm whitespace-pre-wrap">{data.review_log}</pre>
      ) : (
        <p className="text-stone">No reviews yet. They run each night (see .github/workflows/nightly-review.yml).</p>
      )}
    </div>
  );
}
