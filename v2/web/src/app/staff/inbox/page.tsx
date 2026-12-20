"use client";

import { useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { apiSend, refreshAll, useStaffApi } from "@/lib/api";
import { timeLabel } from "@/lib/format";
import type { ChatMsg } from "@/lib/types";
import { btn } from "@/lib/ui";

type H = {
  id: number; category: string; reason: string; status: "open" | "answered"; created_at: string; staff_reply: string | null;
  answered_by: string | null; member: { id: number; name: string; email: string; plan: string; allergies: string[] }; messages: ChatMsg[];
};

const CATEGORY: Record<string, string> = { question: "Question", complaint: "Complaint", missing: "Missing / damaged", cancel: "Wants to cancel", other: "Other" };

export default function InboxPage() {
  const { data, mutate } = useStaffApi<{ handoffs: H[] }>("/api/staff/inbox");
  const flash = useFlash();
  const [selected, setSelected] = useState<number | null>(null);
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);

  if (!data) return <Loading />;
  const current = data.handoffs.find((h) => h.id === selected) ?? data.handoffs.find((h) => h.status === "open") ?? data.handoffs[0];

  async function send() {
    if (!current || !reply.trim()) return;
    setBusy(true);
    try {
      await apiSend(`/api/staff/inbox/${current.id}/reply`, { text: reply });
      flash.show(`Reply sent to ${current.member.name}. It appears in their chat.`);
      setReply("");
      await mutate();
      refreshAll();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-8 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3rem)]">Care inbox</h1>
      <p className="mt-1 mb-6 text-stone">
        Conversations the dinner helper handed to a person: questions it couldn&apos;t answer, complaints, missing dinners and cancel requests.
        Your reply appears in the member&apos;s chat.
      </p>
      <div className="grid gap-6 lg:grid-cols-[360px_minmax(0,1fr)]">
        <ul className="max-h-[70vh] overflow-y-auto rounded-md border border-line bg-surface">
          {data.handoffs.map((h) => (
            <li key={h.id}>
              <button
                onClick={() => setSelected(h.id)}
                className={`block w-full cursor-pointer border-b border-line px-4 py-3 text-left ${current?.id === h.id ? "bg-leaf" : "hover:bg-paper"}`}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="font-medium">{h.member.name}</span>
                  <span className={`rounded-full px-2 py-0.5 text-xs ${h.status === "open" ? "bg-tomato text-white" : "bg-line text-stone"}`}>
                    {h.status === "open" ? "Open" : "Answered"}
                  </span>
                </span>
                <span className="block text-xs text-stone">
                  {CATEGORY[h.category] ?? h.category} · {timeLabel(h.created_at)}
                </span>
                <span className="mt-1 block truncate text-sm">{h.reason}</span>
              </button>
            </li>
          ))}
        </ul>
        {current && (
          <section className="min-w-0 rounded-md border border-line bg-surface p-5">
            <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-2xl">{current.member.name}</h2>
              <p className="text-sm text-stone">
                {current.member.email} · {current.member.plan} plan
                {current.member.allergies.length > 0 && ` · allergies: ${current.member.allergies.join(", ")}`}
              </p>
            </div>
            <p className="mb-4 rounded-md bg-paper px-3 py-2 text-sm">
              <span className="font-semibold">{CATEGORY[current.category]}:</span> {current.reason}
            </p>
            <div className="mb-4 max-h-[40vh] space-y-2 overflow-y-auto">
              {current.messages.map((m) => (
                <p key={m.id} className={`rounded-md px-3 py-2 text-sm whitespace-pre-line ${m.role === "user" ? "bg-leaf" : m.role === "staff" ? "border border-tomato" : m.role === "notice" ? "text-center text-xs text-stone" : "bg-paper"}`}>
                  {m.role !== "notice" && <span className="mr-1 font-semibold">{m.role === "user" ? "Member" : m.role === "staff" ? "Team" : "Helper"}:</span>}
                  {m.text}
                </p>
              ))}
            </div>
            {current.status === "answered" && current.staff_reply ? (
              <p className="text-sm text-stone">Answered by {current.answered_by}.</p>
            ) : (
              <div className="grid gap-2">
                <label htmlFor="reply" className="font-medium">
                  Reply
                </label>
                <textarea id="reply" rows={4} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Write to the member…" />
                <button disabled={busy || !reply.trim()} onClick={send} className={btn("primary", "md", "justify-self-start")}>
                  Send reply
                </button>
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
