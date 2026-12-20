"use client";

import Link from "next/link";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { apiSend, useApi, useReference } from "@/lib/api";
import { shortDate, sydneyDate } from "@/lib/format";
import { btn, card } from "@/lib/ui";

type CancelState = { pending: { created_at: string } | null };

export default function CancelPage() {
  // Loading this page logs a cancel-page visit (v2's cancel-risk score uses it).
  const { data, mutate } = useApi<CancelState>("/api/account/cancel");
  const { data: ref } = useReference();
  const flash = useFlash();
  const [reason, setReason] = useState("");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiSend<CancelState & { message: string }>("/api/account/cancel", { reason, details });
      flash.show(res.message);
      await mutate({ pending: res.pending }, { revalidate: false });
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  if (!data || !ref) return <Loading />;
  return (
    <div className="mx-auto w-full max-w-[720px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Cancel your plan</h1>
      {data.pending ? (
        <p className="mt-4 rounded-md border border-line bg-surface p-4">
          We&apos;ve got your request from {shortDate(sydneyDate(data.pending.created_at))}. Someone from our team will contact you within 1
          business day to finish cancelling.
        </p>
      ) : (
        <>
          <p className="text-stone">
            Tell us why you&apos;re leaving and our team will contact you within 1 business day to finish cancelling. Your dinners continue
            until then.
          </p>
          <p className="mt-2 text-stone">
            Just need a break? <Link href="/account#pause">Pause for up to 4 weeks</Link> instead.
          </p>
          <form onSubmit={submit} className={`${card} my-6 grid gap-5`}>
            <fieldset>
              <legend className="mb-2.5 font-semibold">Why are you cancelling?</legend>
              {ref.cancel_reasons.map((r) => (
                <label key={r} className="flex items-center gap-2 py-1">
                  <input type="radio" name="reason" required checked={reason === r} onChange={() => setReason(r)} /> {r}
                </label>
              ))}
            </fieldset>
            <label className="grid gap-1.5">
              <span className="font-medium">Anything else? (optional)</span>
              <textarea rows={3} value={details} onChange={(e) => setDetails(e.target.value)} />
            </label>
            <button disabled={busy} className={btn("outline")}>
              Send cancel request
            </button>
          </form>
        </>
      )}
    </div>
  );
}
