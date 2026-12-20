"use client";

import { useState } from "react";

import { MealImage } from "@/components/meal-image";
import { apiSend } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { ChatCard, ChatMsg, ChatPayload } from "@/lib/types";
import { btn } from "@/lib/ui";

export type OnAction = (path: string, body?: unknown) => void;

/** The cards a message carries (older "rate" messages kept the card on `data` itself). */
export function cardsOf(m: ChatMsg): ChatCard[] {
  return m.data?.cards ?? (m.data?.type === "rate" ? [m.data as ChatCard] : []);
}

export function hasMemberMessage(data: ChatPayload | undefined) {
  return !!data?.messages.some((m) => m.role === "user");
}

export function hasPendingProposal(data: ChatPayload | undefined) {
  return !!data?.messages.some((m) => cardsOf(m).some((c) => c.type === "proposal" && c.status === "pending"));
}

export function Bubble({ role, text }: { role: ChatMsg["role"]; text: string }) {
  if (role === "notice") return <p className="text-center text-xs text-stone">{text}</p>;
  const mine = role === "user";
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-[0.95rem] break-words whitespace-pre-line ${
          mine ? "rounded-br-sm bg-green text-paper" : role === "staff" ? "rounded-bl-sm border border-tomato bg-surface" : "rounded-bl-sm bg-surface shadow-sm"
        }`}
      >
        {role === "staff" && <p className="eyebrow mb-1 text-tomato-dark">From our team</p>}
        {text}
      </div>
    </div>
  );
}

export function Message({ m, busy, onAction, onNewChat }: { m: ChatMsg; busy: boolean; onAction: OnAction; onNewChat?: () => void }) {
  return (
    <div className="space-y-2">
      {m.text && <Bubble role={m.role} text={m.text} />}
      {cardsOf(m).map((c, i) => (
        <Card key={i} card={c} busy={busy} onAction={onAction} onNewChat={onNewChat} />
      ))}
    </div>
  );
}

export function Card({ card, busy, onAction, onNewChat }: { card: ChatCard; busy: boolean; onAction: OnAction; onNewChat?: () => void }) {
  if (card.type === "proposal") {
    return (
      <div className="rounded-lg border border-green bg-surface p-3">
        <p className="eyebrow mb-2 text-green">{card.status === "pending" ? "Confirm these changes" : card.status === "confirmed" ? "Confirmed" : "Not changed"}</p>
        <ul className="mb-3 space-y-2">
          {card.items.map((it, i) => (
            <li key={i} className="flex items-center gap-2.5">
              {it.image && <MealImage src={it.image} name="" className="size-10 shrink-0 rounded" sizes="40px" />}
              <div className="min-w-0 text-sm">
                <p className="font-medium">{it.label}</p>
                {it.reason && <p className="text-stone">{it.reason}</p>}
              </div>
            </li>
          ))}
        </ul>
        {card.status === "pending" && (
          <div className="flex gap-2">
            <button disabled={busy} onClick={() => onAction(`/api/chat/actions/${card.action_id}/confirm`)} className={btn("primary", "sm")}>
              Confirm
            </button>
            <button disabled={busy} onClick={() => onAction(`/api/chat/actions/${card.action_id}/cancel`)} className={btn("ghost", "sm")}>
              Cancel
            </button>
          </div>
        )}
      </div>
    );
  }
  if (card.type === "rate") return <RateCard dinners={card.dinners} />;
  if (card.type === "handoff")
    return <p className="rounded-md bg-leaf px-3 py-2 text-sm">Passed to a person on our team. They&apos;ll reply here.</p>;
  if (card.type === "offer_handoff")
    return (
      <button disabled={busy} onClick={() => onAction("/api/chat/handoff")} className={btn("outline", "sm")}>
        Pass my message to a person
      </button>
    );
  if (card.type === "profile_saved") return <p className="text-center text-xs text-stone">Saved to your taste profile</p>;
  if (card.type === "concluded") return <ConcludedCard summary={card.summary} busy={busy} onNewChat={onNewChat} />;
  return null;
}

/** The end of a conversation: what was saved, and a way to start over. */
export function ConcludedCard({ summary, busy, onNewChat }: { summary: string | null; busy: boolean; onNewChat?: () => void }) {
  return (
    <div className="rounded-lg border border-line bg-leaf/60 p-4">
      <p className="eyebrow mb-1.5 flex items-center gap-1.5 text-green">
        <span aria-hidden>✓</span> Chat saved
      </p>
      {summary ? <p className="text-sm">{summary}</p> : <p className="text-sm text-stone">This conversation is wrapped up.</p>}
      {onNewChat && (
        <button disabled={busy} onClick={onNewChat} className={btn("primary", "sm", "mt-3")}>
          Start a new chat
        </button>
      )}
    </div>
  );
}

function RateCard({ dinners }: { dinners: { dinner_id: number; date: string; name: string; image: string }[] }) {
  const [rated, setRated] = useState<Record<number, number>>({});
  const [error, setError] = useState<string | null>(null);
  async function rate(id: number, stars: number) {
    try {
      await apiSend("/api/chat/rate", { dinner_id: id, stars });
      setRated((r) => ({ ...r, [id]: stars }));
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }
  return (
    <div className="rounded-lg border border-line bg-surface p-3">
      <ul className="space-y-2">
        {dinners.map((d) => (
          <li key={d.dinner_id} className="flex items-center gap-2.5">
            <MealImage src={d.image} name={d.name} className="size-10 shrink-0 rounded" sizes="40px" />
            <div className="min-w-0 flex-1 text-sm">
              <p className="truncate font-medium">{d.name}</p>
              <p className="text-xs text-stone">{shortDate(d.date)}</p>
            </div>
            <div role="radiogroup" aria-label={`Rate ${d.name}`} className="flex">
              {[1, 2, 3, 4, 5].map((s) => (
                <button
                  key={s}
                  role="radio"
                  aria-checked={rated[d.dinner_id] === s}
                  aria-label={`${s} star${s > 1 ? "s" : ""}`}
                  onClick={() => rate(d.dinner_id, s)}
                  className={`cursor-pointer px-0.5 text-lg ${(rated[d.dinner_id] ?? 0) >= s ? "text-tomato" : "text-line-strong"}`}
                >
                  ★
                </button>
              ))}
            </div>
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="mt-2 text-sm text-tomato-dark">
          {error}
        </p>
      )}
    </div>
  );
}
