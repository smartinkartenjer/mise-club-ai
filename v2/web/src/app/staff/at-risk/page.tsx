"use client";

import { useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { apiSend, useStaffApi } from "@/lib/api";
import { longDate } from "@/lib/format";
import { btn } from "@/lib/ui";

type Row = {
  id: number; score: number; level: "high" | "watch"; last_week: number | null; winback_draft: string | null;
  draft_status: "none" | "drafted" | "sent" | "dismissed";
  reasons: { signal: string; points: number; detail: string }[];
  member: { id: number; name: string; email: string; plan: string; nights: number; status: string };
};

export default function AtRiskPage() {
  const { data, mutate } = useStaffApi<{ week_of: string | null; members: Row[] }>("/api/staff/risk");
  const flash = useFlash();
  const [busy, setBusy] = useState(false);

  async function rescore() {
    setBusy(true);
    try {
      const r = await apiSend<{ scored: number; high: number }>("/api/staff/risk/run");
      flash.show(`Scored ${r.scored} members. ${r.high} at high risk.`);
      await mutate();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  if (!data) return <Loading />;
  const high = data.members.filter((m) => m.level === "high");
  const watch = data.members.filter((m) => m.level === "watch");

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-8 pb-18 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[clamp(2rem,4vw,3rem)]">At-risk members</h1>
          <p className="mt-1 max-w-[72ch] text-stone">
            Scored every Monday from simple rules you can read: skipping 30%+ of nights (25), average rating under 3 (20), activity down by
            half (15), a complaint in chat (20), a cancel page visit (20). 70+ is high risk. Each high-risk member gets a suggested
            message; a person edits and sends it. Nothing goes out automatically.
          </p>
        </div>
        <button disabled={busy} onClick={rescore} className={btn("ghost")}>
          {busy ? "Scoring…" : "Re-score this week"}
        </button>
      </div>
      {data.week_of && <p className="eyebrow mt-6 mb-2 text-stone">Week of {longDate(data.week_of)}</p>}

      <h2 className="mt-4 mb-3 text-2xl">High risk ({high.length})</h2>
      <ul className="grid gap-4">
        {high.map((r) => (
          <RiskCard key={r.id} row={r} onChanged={() => mutate()} />
        ))}
        {high.length === 0 && <p className="text-stone">Nobody at high risk this week.</p>}
      </ul>

      <h2 className="mt-10 mb-3 text-2xl">Worth watching ({watch.length})</h2>
      <div className="overflow-x-auto rounded-md border border-line bg-surface">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-stone">
              <th className="px-4 py-2.5 font-medium">Member</th>
              <th className="px-3 py-2.5 text-right font-medium">Score</th>
              <th className="px-4 py-2.5 font-medium">Why</th>
            </tr>
          </thead>
          <tbody>
            {watch.map((r) => (
              <tr key={r.id} className="border-b border-line last:border-0">
                <td className="px-4 py-2.5">
                  <span className="font-medium">{r.member.name}</span>
                  <span className="block text-xs text-stone">
                    {r.member.plan} · {r.member.nights} nights a week
                  </span>
                </td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  {r.score}
                  {r.last_week != null && r.last_week !== r.score && (
                    <span className={`ml-1 text-xs ${r.score > r.last_week ? "text-tomato-dark" : "text-green"}`}>
                      ({r.score > r.last_week ? "+" : ""}
                      {r.score - r.last_week})
                    </span>
                  )}
                </td>
                <td className="px-4 py-2.5">{r.reasons.map((x) => x.detail).join("; ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RiskCard({ row, onChanged }: { row: Row; onChanged: () => void }) {
  const flash = useFlash();
  const [draft, setDraft] = useState(row.winback_draft ?? "");
  const [busy, setBusy] = useState(false);

  async function update(body: Record<string, string>, message: string) {
    setBusy(true);
    try {
      await apiSend(`/api/staff/risk/${row.id}`, body, "PUT");
      flash.show(message);
      onChanged();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function redraft() {
    setBusy(true);
    try {
      const r = await apiSend<{ winback_draft: string }>(`/api/staff/risk/${row.id}/draft`);
      setDraft(r.winback_draft);
      flash.show("New draft written.");
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="grid gap-5 rounded-md border border-line bg-surface p-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
      <div>
        <div className="mb-2 flex items-center gap-3">
          <span className="grid size-14 shrink-0 place-items-center rounded-full bg-tomato font-serif text-2xl font-semibold text-white">{row.score}</span>
          <div>
            <p className="text-lg font-semibold">{row.member.name}</p>
            <p className="text-sm text-stone">
              {row.member.email} · {row.member.plan} · {row.member.nights} nights a week
              {row.last_week != null && ` · last week ${row.last_week}`}
            </p>
          </div>
        </div>
        <ul className="mt-3 space-y-1.5 text-sm">
          {row.reasons.map((x) => (
            <li key={x.signal} className="flex gap-2">
              <span className="w-8 shrink-0 text-right font-semibold text-tomato-dark tabular-nums">+{x.points}</span>
              {x.detail}
            </li>
          ))}
        </ul>
      </div>
      <div className="grid gap-2">
        <label htmlFor={`draft-${row.id}`} className="flex items-center justify-between font-medium">
          Suggested message
          <span className={`text-xs font-normal ${row.draft_status === "sent" ? "text-green" : "text-stone"}`}>
            {row.draft_status === "sent" ? "Marked as sent" : row.draft_status === "dismissed" ? "Dismissed" : "Draft: edit before sending"}
          </span>
        </label>
        <textarea id={`draft-${row.id}`} rows={6} value={draft} onChange={(e) => setDraft(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          <button disabled={busy} onClick={() => update({ winback_draft: draft, draft_status: "sent" }, `Marked as sent to ${row.member.name}.`)} className={btn("primary", "sm")}>
            Mark as sent
          </button>
          <button disabled={busy} onClick={() => update({ winback_draft: draft }, "Draft saved.")} className={btn("ghost", "sm")}>
            Save draft
          </button>
          <button disabled={busy} onClick={redraft} className={btn("ghost", "sm")}>
            Write a new draft
          </button>
          <button disabled={busy} onClick={() => update({ draft_status: "dismissed" }, "Dismissed for this week.")} className="cursor-pointer px-2 text-sm text-stone underline">
            Dismiss
          </button>
        </div>
        <p className="text-xs text-stone">The demo doesn&apos;t send email: &quot;Mark as sent&quot; records that a person sent it.</p>
      </div>
    </li>
  );
}
