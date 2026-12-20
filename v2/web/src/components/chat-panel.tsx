"use client";

import { useEffect, useRef, useState } from "react";

import { useFlash } from "@/components/flash";
import { MealImage } from "@/components/meal-image";
import { apiSend, refreshAll, useApi, useSession } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { ChatCard, ChatMsg, ChatPayload } from "@/lib/types";
import { btn } from "@/lib/ui";

const SUGGESTIONS = ["Pick my dinners for this week", "Skip Friday", "Something quick and vegetarian?", "Is Wednesday's fish safe for a nut allergy?"];

/** The member chat helper: a button in the corner that opens a chat panel. v2 only. */
export function ChatPanel() {
  const { data: session } = useSession();
  const [open, setOpen] = useState(false);
  if (!session?.member) return null;
  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          className="fixed right-5 bottom-20 z-40 flex items-center gap-2.5 rounded-full bg-green px-5 py-3.5 font-medium text-paper shadow-xl hover:bg-green-dark"
          style={{ marginRight: "env(safe-area-inset-right, 0px)" }}
        >
          <span aria-hidden className="text-lg">✦</span> Ask Mise
        </button>
      )}
      {open && <ChatWindow onClose={() => setOpen(false)} />}
    </>
  );
}

function ChatWindow({ onClose }: { onClose: () => void }) {
  const { data, mutate } = useApi<ChatPayload>("/api/chat");
  const flash = useFlash();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [pendingText, setPendingText] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [data, pendingText]);

  async function call(path: string, body?: unknown) {
    setBusy(true);
    try {
      const res = await apiSend<ChatPayload>(path, body);
      await mutate(res, { revalidate: false });
      refreshAll(); // changes made through the chat show up on the page behind it
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
      setPendingText(null);
    }
  }

  function send(message: string) {
    const t = message.trim();
    if (!t || busy) return;
    setText("");
    setPendingText(t);
    call("/api/chat/message", { text: t });
  }

  const messages = data?.messages ?? [];
  const onlyGreeting = messages.length <= 1;

  return (
    <section
      aria-label="Mise dinner helper"
      className="fixed inset-x-0 bottom-0 z-50 flex h-[85vh] flex-col border-t border-line bg-paper shadow-2xl sm:inset-x-auto sm:right-5 sm:bottom-5 sm:h-[640px] sm:max-h-[calc(100vh-40px)] sm:w-[420px] sm:rounded-xl sm:border"
    >
      <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div>
          <p className="font-serif text-lg font-semibold">Mise dinner helper</p>
          <p className="text-xs text-stone">
            {data && !data.ai_enabled ? "AI is off: a person can still help" : "Changes need your OK · a person can step in"}
          </p>
        </div>
        <div className="flex items-center gap-1">
          <button disabled={busy} onClick={() => call("/api/chat/new")} className="cursor-pointer rounded px-2 py-1 text-sm text-green underline">
            New chat
          </button>
          <button onClick={onClose} aria-label="Close chat" className="cursor-pointer px-2 text-2xl leading-none">
            ×
          </button>
        </div>
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite">
        {messages.map((m) => (
          <Message key={m.id} m={m} busy={busy} onAction={call} />
        ))}
        {pendingText && (
          <>
            <Bubble role="user" text={pendingText} />
            <p className="flex items-center gap-2 text-sm text-stone">
              <span className="inline-flex gap-1">
                <span className="size-1.5 animate-bounce rounded-full bg-stone" />
                <span className="size-1.5 animate-bounce rounded-full bg-stone [animation-delay:120ms]" />
                <span className="size-1.5 animate-bounce rounded-full bg-stone [animation-delay:240ms]" />
              </span>
              Thinking…
            </p>
          </>
        )}
        {onlyGreeting && !pendingText && (
          <div className="flex flex-wrap gap-2 pt-1">
            {SUGGESTIONS.map((s) => (
              <button key={s} disabled={busy} onClick={() => send(s)} className="cursor-pointer rounded-full border border-line-strong bg-surface px-3 py-1.5 text-sm">
                {s}
              </button>
            ))}
          </div>
        )}
        <div ref={end} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="flex gap-2 border-t border-line p-3"
      >
        <label htmlFor="chat-input" className="sr-only">
          Message the dinner helper
        </label>
        <input
          id="chat-input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask about dinners, skip a night…"
          autoComplete="off"
          maxLength={2000}
        />
        <button disabled={busy || !text.trim()} className={btn("primary", "md", "shrink-0")}>
          Send
        </button>
      </form>
    </section>
  );
}

function Bubble({ role, text }: { role: ChatMsg["role"]; text: string }) {
  if (role === "notice") return <p className="text-center text-xs text-stone">{text}</p>;
  const mine = role === "user";
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-[0.95rem] whitespace-pre-line ${
          mine ? "rounded-br-sm bg-green text-paper" : role === "staff" ? "rounded-bl-sm border border-tomato bg-surface" : "rounded-bl-sm bg-surface shadow-sm"
        }`}
      >
        {role === "staff" && <p className="eyebrow mb-1 text-tomato-dark">From our team</p>}
        {text}
      </div>
    </div>
  );
}

function Message({ m, busy, onAction }: { m: ChatMsg; busy: boolean; onAction: (path: string, body?: unknown) => void }) {
  const cards: ChatCard[] = m.data?.cards ?? (m.data?.type === "rate" ? [m.data as ChatCard] : []);
  return (
    <div className="space-y-2">
      <Bubble role={m.role} text={m.text} />
      {cards.map((c, i) => (
        <Card key={i} card={c} busy={busy} onAction={onAction} />
      ))}
    </div>
  );
}

function Card({ card, busy, onAction }: { card: ChatCard; busy: boolean; onAction: (path: string, body?: unknown) => void }) {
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
  return null;
}

function RateCard({ dinners }: { dinners: { dinner_id: number; date: string; name: string; image: string }[] }) {
  const flash = useFlash();
  const [rated, setRated] = useState<Record<number, number>>({});
  async function rate(id: number, stars: number) {
    try {
      await apiSend("/api/chat/rate", { dinner_id: id, stars });
      setRated((r) => ({ ...r, [id]: stars }));
    } catch (err) {
      flash.show((err as Error).message, "error");
    }
  }
  return (
    <ul className="space-y-2 rounded-lg border border-line bg-surface p-3">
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
  );
}
