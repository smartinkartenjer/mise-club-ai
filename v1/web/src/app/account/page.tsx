"use client";

import Link from "next/link";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { PlanFields, type PlanValue } from "@/components/plan-fields";
import { apiSend, refreshAll, useApi, useReference } from "@/lib/api";
import { longDate } from "@/lib/format";
import type { Member, Reference } from "@/lib/types";
import { btn, card } from "@/lib/ui";

export default function AccountPage() {
  const { data, mutate } = useApi<{ member: Member }>("/api/account");
  const { data: ref } = useReference();
  if (!data || !ref) return <Loading />;
  // Re-mount the form when the saved member changes so the fields show the saved values.
  return <AccountForms key={JSON.stringify(data.member)} member={data.member} ref_={ref} onSaved={() => mutate()} />;
}

function AccountForms({ member, ref_, onSaved }: { member: Member; ref_: Reference; onSaved: () => void }) {
  const flash = useFlash();
  const [plan, setPlan] = useState<PlanValue>({
    plan: member.plan,
    default_format: member.default_format,
    delivery_days: member.delivery_days,
  });
  const [diet, setDiet] = useState(member.diet);
  const [allergens, setAllergens] = useState<string[]>(member.allergens);
  const [leaveAt, setLeaveAt] = useState(member.leave_at);
  const [weeks, setWeeks] = useState(1);
  const [busy, setBusy] = useState(false);

  async function run(path: string, body?: unknown, method = "POST") {
    setBusy(true);
    try {
      const res = await apiSend<{ message: string }>(path, body, method);
      flash.show(res.message);
      onSaved();
      refreshAll();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[760px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Your account</h1>
      <p className="text-stone">
        {member.first_name} {member.last_name} · {member.email} · {member.address_line}, {member.suburb} NSW {member.postcode}
      </p>

      <form
        className={`${card} my-6 grid gap-6`}
        onSubmit={(e) => {
          e.preventDefault();
          run("/api/account", { ...plan, diet, allergens, leave_at: leaveAt }, "PUT");
        }}
      >
        <h2 className="text-2xl">Plan and preferences</h2>
        <PlanFields ref_={ref_} value={plan} onChange={setPlan} />
        <p className="-mt-2 text-sm text-stone">Changes apply to nights that haven&apos;t passed their cut-off.</p>
        <fieldset>
          <legend className="mb-2.5 font-semibold">Diet</legend>
          <div className="flex gap-6">
            {[
              ["none", "Everything"],
              ["vegetarian", "Vegetarian"],
            ].map(([value, label]) => (
              <label key={value} className="flex items-center gap-2">
                <input type="radio" name="diet" checked={diet === value} onChange={() => setDiet(value as Member["diet"])} /> {label}
              </label>
            ))}
          </div>
          <p className="mt-1.5 text-sm text-stone">Used when our chef picks a dinner for you.</p>
        </fieldset>
        <fieldset>
          <legend className="mb-2.5 font-semibold">Allergies</legend>
          <div className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-3">
            {Object.entries(ref_.allergens).map(([code, name]) => (
              <label key={code} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={allergens.includes(code)}
                  onChange={(e) => setAllergens(e.target.checked ? [...allergens, code] : allergens.filter((a) => a !== code))}
                />{" "}
                {name}
              </label>
            ))}
          </div>
          <p className="mt-1.5 text-sm text-stone">
            We&apos;ll never send you a dinner containing these. Our kitchen handles all major allergens, so we can&apos;t promise a dinner is
            free of traces.
          </p>
        </fieldset>
        <label className="grid gap-1.5">
          <span className="font-medium">Where should we leave your dinner?</span>
          <input type="text" value={leaveAt} maxLength={60} onChange={(e) => setLeaveAt(e.target.value)} />
        </label>
        <button disabled={busy || plan.delivery_days.length < ref_.min_nights} className={btn("primary")}>
          Save
        </button>
      </form>

      <section id="pause" className={`${card} my-6`}>
        <h2 className="mb-2 text-2xl">Pause</h2>
        {member.status === "paused" && member.paused_until ? (
          <>
            <p className="mb-3">Your plan is paused until {longDate(member.paused_until)}.</p>
            <button disabled={busy} onClick={() => run("/api/account/resume")} className={btn("outline")}>
              Resume now
            </button>
          </>
        ) : (
          <>
            <p className="text-stone">Going away? Pause for up to 4 weeks. You won&apos;t be charged while paused.</p>
            <form
              className="mt-3 flex flex-wrap items-center gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                run("/api/account/pause", { weeks });
              }}
            >
              <label htmlFor="weeks" className="sr-only">
                How many weeks
              </label>
              <select id="weeks" value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} className="!w-auto flex-1">
                {[1, 2, 3, 4].map((n) => (
                  <option key={n} value={n}>
                    {n} week{n > 1 ? "s" : ""}
                  </option>
                ))}
              </select>
              <button disabled={busy} className={btn("outline")}>
                Pause
              </button>
            </form>
          </>
        )}
      </section>

      <section className={`${card} my-6`}>
        <h2 className="mb-2 text-2xl">Cancel</h2>
        <p className="text-stone">
          We&apos;re sorry to see you go. <Link href="/account/cancel">Request to cancel</Link>
        </p>
      </section>
    </div>
  );
}
