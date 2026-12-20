"use client";

import { useState } from "react";
import useSWR from "swr";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { apiGet, apiSend, useStaffApi } from "@/lib/api";
import { longDate, money, timeLabel } from "@/lib/format";
import type { StaffSession } from "@/lib/types";
import { btn, card } from "@/lib/ui";

type Line = { slug: string; name: string; needed: number; unit: string; packs: number; pack_size: number; cost_cents: number; for: string[] };
type Order = { supplier: string; name: string; lines: Line[]; total_cents: number; min_order_cents: number; delivers: string };
type Flag = { level: "high" | "medium" | "info"; kind: string; text: string };
type Run = {
  id: number; date: string; status: "draft" | "approved" | "sent"; brief: string | null; ai_used: boolean;
  prep: { dinners: number; heat_dinners: number; kit_dinners: number; serves: number;
          recipes: { recipe_id: number; name: string; heat_serves: number; kit_serves: number; heat_dinners: number; kit_dinners: number; allergens: string[] }[];
          allergy_orders: { order: string; member: string; allergies: string[]; dinner: string; format: string; serves: number }[] };
  supplier_orders: Order[]; flags: Flag[]; created_at: string; approved_by: string | null; approved_at: string | null; order_total_cents: number;
};

const FLAG_STYLE: Record<string, string> = { high: "border-tomato bg-tomato-soft", medium: "border-[#c98a1b] bg-[#fdf3e1]", info: "border-green bg-leaf" };

export default function KitchenPage() {
  const { data, mutate } = useStaffApi<{ runs: Run[]; ready_dates: string[] }>("/api/staff/kitchen");
  const { data: session } = useSWR<StaffSession>("/api/staff/session", apiGet);
  const flash = useFlash();
  const [busy, setBusy] = useState<string | null>(null);

  async function act(key: string, path: string, message: string) {
    setBusy(key);
    try {
      await apiSend(path);
      flash.show(message);
      await mutate();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(null);
    }
  }

  if (!data) return <Loading />;
  const canApprove = session?.staff && ["chef", "ceo"].includes(session.staff.role);

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-8 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3rem)]">Kitchen</h1>
      <p className="mt-1 mb-6 max-w-[70ch] text-stone">
        The kitchen agent turns each night&apos;s locked orders into a prep list and supplier orders, checks pantry stock and flags
        problems. Nothing goes to a supplier until the head chef approves it. Orders lock at 11:59pm two days before; supplier orders
        are due by 10am the day before.
      </p>
      {data.ready_dates.map((d) => (
        <div key={d} className={`${card} mb-6 flex flex-wrap items-center justify-between gap-4`}>
          <p>
            Orders for <strong>{longDate(d)}</strong> are locked and ready to plan.
          </p>
          <button disabled={!!busy} onClick={() => act(d, `/api/staff/kitchen/${d}/draft`, "The kitchen agent drafted the run.")} className={btn("primary")}>
            {busy === d ? "Planning…" : "Run the kitchen agent"}
          </button>
        </div>
      ))}
      {[...data.runs].reverse().map((run) => (
        <RunView key={run.id} run={run} busy={busy} canApprove={!!canApprove} act={act} />
      ))}
    </div>
  );
}

function RunView({ run, busy, canApprove, act }: { run: Run; busy: string | null; canApprove: boolean; act: (k: string, p: string, m: string) => void }) {
  const draft = run.status === "draft";
  return (
    <section className={`${card} mb-8`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="eyebrow mb-1 text-green">{draft ? "Waiting for the chef" : `Approved by ${run.approved_by} · sent`}</p>
          <h2 className="text-3xl">{longDate(run.date)}</h2>
          <p className="text-stone">
            {run.prep.dinners} dinners · {run.prep.serves} serves · {run.prep.heat_dinners} ready to heat, {run.prep.kit_dinners} kits · supplier
            orders {money(run.order_total_cents)}
          </p>
        </div>
        {draft && (
          <div className="flex flex-wrap gap-2">
            <button disabled={!!busy} onClick={() => act(`redo-${run.id}`, `/api/staff/kitchen/${run.date}/draft`, "Re-planned with the latest orders.")} className={btn("ghost")}>
              {busy === `redo-${run.id}` ? "Planning…" : run.brief ? "Re-run agent" : "Ask the agent for a brief"}
            </button>
            <button
              disabled={!!busy || !canApprove}
              title={canApprove ? undefined : "Only the head chef can approve"}
              onClick={() => act(`ok-${run.id}`, `/api/staff/kitchen/runs/${run.id}/approve`, "Approved. Supplier orders sent.")}
              className={btn("primary")}
            >
              Approve and send orders
            </button>
          </div>
        )}
      </div>

      {run.brief && (
        <div className="mb-5 rounded-md border border-line bg-paper p-4">
          <p className="eyebrow mb-1.5">{run.ai_used ? "Kitchen agent's brief" : "Note"}</p>
          <p className="whitespace-pre-line">{run.brief}</p>
        </div>
      )}

      {run.flags.length > 0 && (
        <ul className="mb-6 grid gap-2">
          {run.flags.map((f, i) => (
            <li key={i} className={`rounded-r-md border-l-[3px] px-3.5 py-2 text-sm ${FLAG_STYLE[f.level] ?? FLAG_STYLE.info}`}>
              <span className="font-semibold capitalize">{f.kind === "agent" ? "Agent" : f.kind}: </span>
              {f.text}
            </li>
          ))}
        </ul>
      )}

      <div className="grid gap-8 lg:grid-cols-2">
        <div className="min-w-0">
          <h3 className="mb-2 text-xl">Prep list</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-left text-stone">
                  <th className="py-2 pr-3 font-medium">Dinner</th>
                  <th className="px-2 py-2 text-right font-medium">Heat</th>
                  <th className="px-2 py-2 text-right font-medium">Kits</th>
                  <th className="py-2 pl-2 text-right font-medium">Serves</th>
                </tr>
              </thead>
              <tbody>
                {run.prep.recipes.map((r) => (
                  <tr key={r.recipe_id} className="border-b border-line">
                    <td className="py-2 pr-3">{r.name}</td>
                    <td className="px-2 py-2 text-right tabular-nums">{r.heat_serves}</td>
                    <td className="px-2 py-2 text-right tabular-nums">{r.kit_serves}</td>
                    <td className="py-2 pl-2 text-right font-medium tabular-nums">{r.heat_serves + r.kit_serves}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {run.prep.allergy_orders.length > 0 && (
            <>
              <h3 className="mt-6 mb-2 text-xl">Allergy orders: pack apart</h3>
              <ul className="divide-y divide-line border-y border-line text-sm">
                {run.prep.allergy_orders.map((a) => (
                  <li key={a.order} className="py-2">
                    <span className="font-medium">{a.order}</span> · {a.dinner} ({a.format.toLowerCase()}, {a.serves}) ·{" "}
                    <span className="text-tomato-dark">no {a.allergies.join(", ").toLowerCase()}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div className="min-w-0">
          <h3 className="mb-2 text-xl">Supplier orders</h3>
          {run.supplier_orders.map((o) => (
            <details key={o.supplier} className="mb-3 rounded-md border border-line" open={o.total_cents < o.min_order_cents}>
              <summary className="flex cursor-pointer flex-wrap justify-between gap-2 px-3 py-2.5">
                <span className="font-medium">{o.name}</span>
                <span className="text-sm tabular-nums">
                  {o.lines.length} lines · {money(o.total_cents)}
                  {o.total_cents < o.min_order_cents && <span className="ml-2 text-tomato-dark">under {money(o.min_order_cents)} minimum</span>}
                </span>
              </summary>
              <table className="w-full text-sm">
                <tbody>
                  {o.lines.map((l) => (
                    <tr key={l.slug} className="border-t border-line">
                      <td className="px-3 py-1.5">{l.name}</td>
                      <td className="px-2 py-1.5 text-right text-stone tabular-nums">
                        {l.needed.toLocaleString()} {l.unit}
                      </td>
                      <td className="px-2 py-1.5 text-right tabular-nums">{l.packs} pk</td>
                      <td className="px-3 py-1.5 text-right tabular-nums">{money(l.cost_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          ))}
          <p className="mt-2 text-xs text-stone">
            Fresh goods: tonight&apos;s quantities plus 5%, rounded up to whole packs. Pantry: reordered when stock would fall below its
            reorder level. Drafted {timeLabel(run.created_at)}.
          </p>
        </div>
      </div>
    </section>
  );
}
