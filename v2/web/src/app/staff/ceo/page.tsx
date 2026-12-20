"use client";

import { Loading } from "@/components/loading";
import { useStaffApi } from "@/lib/api";
import { longDate, shortDate } from "@/lib/format";

type Ceo = {
  period: { from: string; to: string };
  chats: { handled: number; resolved_by_ai: number; handed_off: number; resolution_rate: number; weekly: { week_ending: string; chats: number; handed_off: number }[] };
  hours_saved: { care: number; kitchen: number; total: number; per_week: number; assumptions: string };
  cost: { total_usd: number; by_purpose: Record<string, number>; per_chat_usd: number; includes_sample_history: boolean };
  risk: { week_of: string | null; levels: Record<string, number>; reasons: Record<string, number>; trend: { week_of: string; high: number; watch: number }[] };
  evals: Record<string, Record<string, { score: number; passed: boolean; at: string; details: string | null }>>;
};

const REASON: Record<string, string> = {
  skips: "Skipping 30%+ of nights", ratings: "Low ratings", activity: "Less activity", complaint: "Complained in chat", cancel_page: "Visited cancel page",
};
const SUITE: Record<string, string> = {
  allergen_safety: "Allergen safety (picks)", pick_quality: "Picks match what members love", chat_scenarios: "Chat scenarios",
  kitchen_totals: "Kitchen totals vs hand check", risk_backtest: "Cancellers flagged 2+ weeks early", complaint_tags: "Complaint tagging",
};

export default function CeoPage() {
  const { data } = useStaffApi<Ceo>("/api/staff/ceo");
  if (!data) return <Loading />;
  const maxChats = Math.max(1, ...data.chats.weekly.map((w) => w.chats));
  const maxRisk = Math.max(1, ...data.risk.trend.map((t) => t.high + t.watch));
  const reasons = Object.entries(data.risk.reasons).sort((a, b) => b[1] - a[1]);
  const maxReason = Math.max(1, ...reasons.map(([, n]) => n));

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-8 pb-18 sm:px-6">
      <p className="eyebrow mb-1 text-green">CEO page</p>
      <h1 className="text-[clamp(2rem,4vw,3rem)]">How the AI is doing</h1>
      <p className="mt-1 text-stone">
        Last 4 weeks: {longDate(data.period.from)} to {longDate(data.period.to)}
      </p>

      <dl className="my-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Chats handled" value={String(data.chats.handled)} note={`${Math.round(data.chats.resolution_rate * 100)}% without a person · ${data.chats.handed_off} handed off`} />
        <Tile label="Hours saved" value={`${data.hours_saved.per_week}/wk`} note={`${data.hours_saved.care} h care + ${data.hours_saved.kitchen} h kitchen in 4 weeks`} />
        <Tile label="AI cost per chat" value={`$${data.cost.per_chat_usd.toFixed(3)}`} note={`$${data.cost.total_usd.toFixed(2)} total AI spend in 4 weeks`} />
        <Tile
          label="At risk this week"
          value={`${data.risk.levels.high ?? 0} high`}
          note={`${data.risk.levels.watch ?? 0} worth watching · ${data.risk.levels.low ?? 0} low`}
          alert={(data.risk.levels.high ?? 0) > 0}
        />
      </dl>

      <div className="grid gap-8 lg:grid-cols-2">
        <section className="rounded-md border border-line bg-surface p-6">
          <h2 className="mb-1 text-xl">Chats per week</h2>
          <p className="mb-4 text-sm text-stone">Dark: answered by the helper · light: handed to a person</p>
          <div className="flex h-44 items-end gap-2" role="img" aria-label="Bar chart of chats per week">
            {data.chats.weekly.map((w) => (
              <div key={w.week_ending} className="flex flex-1 flex-col items-center gap-1">
                <span className="text-xs tabular-nums">{w.chats}</span>
                <div className="flex w-full flex-col justify-end" style={{ height: `${(w.chats / maxChats) * 130}px` }}>
                  <div className="w-full rounded-t-sm bg-[#9fc3ad]" style={{ height: `${(w.handed_off / Math.max(1, w.chats)) * 100}%` }} />
                  <div className="w-full flex-1 bg-green" />
                </div>
                <span className="text-[0.65rem] text-stone">{shortDate(w.week_ending).slice(4)}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-md border border-line bg-surface p-6">
          <h2 className="mb-1 text-xl">Cancel risk</h2>
          <p className="mb-4 text-sm text-stone">Why members are at risk this week (high + watching)</p>
          <ul className="mb-6 space-y-2">
            {reasons.map(([k, n]) => (
              <li key={k} className="grid grid-cols-[170px_1fr_auto] items-center gap-3 text-sm">
                <span>{REASON[k] ?? k}</span>
                <span className="h-3 rounded-sm bg-tomato" style={{ width: `${(n / maxReason) * 100}%` }} />
                <span className="tabular-nums">{n}</span>
              </li>
            ))}
          </ul>
          <p className="mb-2 text-sm text-stone">High + watching, week by week</p>
          <div className="flex h-20 items-end gap-1.5" role="img" aria-label="Members at risk per week">
            {data.risk.trend.map((t) => (
              <div key={t.week_of} className="flex flex-1 flex-col justify-end" style={{ height: `${((t.high + t.watch) / maxRisk) * 70}px` }} title={`${t.week_of}: ${t.high} high, ${t.watch} watch`}>
                <div className="w-full bg-tomato" style={{ height: `${(t.high / Math.max(1, t.high + t.watch)) * 100}%` }} />
                <div className="w-full flex-1 bg-[#f2b8ad]" />
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="mt-8 rounded-md border border-line bg-surface p-6">
        <h2 className="mb-1 text-xl">Eval scores</h2>
        <p className="mb-4 text-sm text-stone">Same tests on both versions where they apply. Run with <code>make evals</code>.</p>
        {Object.keys(data.evals).length === 0 ? (
          <p className="text-stone">No eval runs yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-left text-stone">
                  <th className="py-2 pr-3 font-medium">Test</th>
                  <th className="px-3 py-2 text-right font-medium">v1 (before)</th>
                  <th className="px-3 py-2 text-right font-medium">v2 (AI)</th>
                  <th className="py-2 pl-3 font-medium">Detail</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.evals).map(([suite, v]) => (
                  <tr key={suite} className="border-b border-line last:border-0">
                    <td className="py-2 pr-3">{SUITE[suite] ?? suite}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{v.v1 ? `${Math.round(v.v1.score * 100)}%` : "—"}</td>
                    <td className={`px-3 py-2 text-right font-semibold tabular-nums ${v.v2 && !v.v2.passed ? "text-tomato-dark" : "text-green"}`}>
                      {v.v2 ? `${Math.round(v.v2.score * 100)}%` : "—"}
                    </td>
                    <td className="py-2 pl-3 text-stone">{v.v2?.details ?? ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <p className="mt-4 text-xs text-stone">
        Hours saved assume {data.hours_saved.assumptions}. AI costs include the made-up sample history before today&apos;s real calls.
      </p>
    </div>
  );
}

function Tile({ label, value, note, alert }: { label: string; value: string; note: string; alert?: boolean }) {
  return (
    <div className={`rounded-md border bg-surface px-5 py-4 ${alert ? "border-tomato" : "border-line"}`}>
      <dt className="eyebrow text-stone">{label}</dt>
      <dd className={`mt-1 font-serif text-4xl font-semibold ${alert ? "text-tomato-dark" : ""}`}>{value}</dd>
      <dd className="mt-1 text-sm text-stone">{note}</dd>
    </div>
  );
}
