"use client";

import { useEffect, useRef, useState } from "react";

import { useApi } from "@/lib/api";
import type { ChatPayload } from "@/lib/types";
import { btn } from "@/lib/ui";

import { Bubble, cardsOf, hasMemberMessage, ConcludedCard, Message, type OnAction } from "./messages";
import { ShowcasePanel, ShowcaseStrip } from "./showcase";

const SUGGESTIONS = ["Pick my dinners for this week", "Skip Friday", "Something quick and vegetarian?", "Is Wednesday's fish safe for a nut allergy?"];

type Props = {
  busy: boolean;
  pendingText: string | null;
  error: string | null;
  onSend: (text: string) => void;
  onAction: OnAction;
  onEnd: () => void;
  onNewChat: () => void;
  onClose: () => void;
};

/** The chat helper as a modal lightbox: dinners on the left (desktop), the conversation on the right.
 * A native <dialog> opened with showModal() gives the focus trap, Esc and an inert page behind. */
export function ChatLightbox({ busy, pendingText, error, onSend, onAction, onEnd, onNewChat, onClose }: Props) {
  const { data, error: loadError } = useApi<ChatPayload>("/api/chat");
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const [text, setText] = useState("");

  // Open as a modal, lock the page's scroll, and put focus in the message box.
  useEffect(() => {
    const d = dialog.current;
    if (d && !d.open) d.showModal();
    const html = document.documentElement;
    const before = html.style.overflow;
    html.style.overflow = "hidden";
    // On a phone, focusing the box would pop the keyboard over the chat; the dialog focuses its first button instead.
    if (window.matchMedia("(min-width: 1024px)").matches) input.current?.focus();
    return () => {
      html.style.overflow = before;
    };
  }, []);

  // Keep the newest message in view.
  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [data, pendingText, error]);

  const messages = data?.messages ?? [];
  const ended = !!data?.ended;
  const onlyGreeting = !hasMemberMessage(data) && !pendingText;
  const hasConcludedCard = messages.some((m) => cardsOf(m).some((c) => c.type === "concluded"));
  const lastId = messages.at(-1)?.id;
  const aiOff = data && !data.ai_enabled;

  function submit() {
    const t = text.trim();
    if (!t || busy || ended) return;
    setText("");
    onSend(t);
  }

  return (
    <dialog
      ref={dialog}
      aria-modal="true"
      aria-labelledby="chat-title"
      aria-describedby="chat-subtitle"
      onCancel={(e) => {
        e.preventDefault(); // Esc: close through our handler so the chat can be concluded
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialog.current) onClose(); // a click on the dimmed backdrop
      }}
      className="fixed inset-0 m-0 h-dvh max-h-none w-full max-w-none overflow-hidden bg-transparent p-0 text-ink backdrop:bg-[rgb(18_24_20/0.72)] backdrop:backdrop-blur-[3px] lg:m-auto lg:h-[min(880px,calc(100dvh-48px))] lg:w-[min(1320px,calc(100vw-48px))] lg:rounded-2xl"
    >
      <div className="flex h-full animate-rise flex-col overflow-hidden bg-paper shadow-2xl motion-reduce:animate-none lg:rounded-2xl">
        <header className="flex shrink-0 items-center justify-between gap-3 border-b border-line bg-surface px-4 py-3 sm:px-6 sm:py-4">
          <div className="flex min-w-0 items-center gap-3">
            <span aria-hidden className="hidden size-10 shrink-0 place-items-center rounded-full bg-green text-lg text-paper sm:grid">
              ✦
            </span>
            <div className="min-w-0">
              <h2 id="chat-title" className="truncate text-xl sm:text-[1.4rem]">
                Mise dinner helper
              </h2>
              <p id="chat-subtitle" className="text-xs leading-snug text-stone sm:text-sm">
                {aiOff ? "AI is off: a person can still help" : "Changes need your OK · a person can step in"}
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {!ended && (
              <button disabled={busy || !hasMemberMessage(data)} onClick={onEnd} className={btn("ghost", "sm")} title="Wrap up and save this conversation">
                End chat
              </button>
            )}
            <button
              onClick={onClose}
              aria-label="Close chat"
              className="grid size-10 cursor-pointer place-items-center rounded-full text-2xl leading-none text-ink hover:bg-paper-deep"
            >
              ×
            </button>
          </div>
        </header>

        <div className="flex min-h-0 flex-1 flex-col lg:grid lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <div className="hidden min-h-0 lg:flex lg:flex-col lg:border-r lg:border-line">
            <ShowcasePanel data={data} busy={busy} onAction={onAction} />
          </div>
          <div className="lg:hidden">
            <ShowcaseStrip data={data} />
          </div>

          <section aria-label="Conversation" className="flex min-h-0 flex-1 flex-col">
            <div ref={scroller} className="flex-1 space-y-3 overflow-y-auto px-4 py-5 sm:px-6" aria-live="polite">
              {!data && !loadError && <p className="text-sm text-stone">Opening the chat…</p>}
              {loadError && <p className="text-sm text-tomato-dark">Couldn&apos;t open the chat. Please try again.</p>}
              {messages.map((m) => (
                <Message key={m.id} m={m} busy={busy} onAction={onAction} onNewChat={ended && m.id === lastId ? onNewChat : undefined} />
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
              {ended && !hasConcludedCard && <ConcludedCard summary={data?.summary ?? null} busy={busy} onNewChat={onNewChat} />}
              {data && onlyGreeting && !ended && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      disabled={busy}
                      onClick={() => onSend(s)}
                      className="cursor-pointer rounded-full border border-line-strong bg-surface px-3 py-1.5 text-sm hover:border-green hover:text-green"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              )}
              {error && (
                <p role="alert" className="rounded-md border-l-[3px] border-tomato bg-tomato-soft px-3 py-2 text-sm">
                  {error}
                </p>
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                submit();
              }}
              className="flex shrink-0 items-end gap-2 border-t border-line bg-surface p-3 sm:px-5 sm:py-4"
              style={{ paddingBottom: "max(0.75rem, env(safe-area-inset-bottom))" }}
            >
              <label htmlFor="chat-input" className="sr-only">
                Message the dinner helper
              </label>
              <textarea
                id="chat-input"
                ref={input}
                rows={1}
                value={text}
                disabled={ended}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    submit();
                  }
                }}
                placeholder={ended ? "This chat has ended. Start a new one above." : "Ask for dinners, skip a night…"}
                autoComplete="off"
                maxLength={2000}
                className="max-h-32 min-h-[46px] resize-none rounded-xl! bg-paper! disabled:cursor-not-allowed disabled:opacity-60"
              />
              <button disabled={busy || ended || !text.trim()} className={btn("primary", "md", "shrink-0 rounded-xl")}>
                Send
              </button>
            </form>
          </section>
        </div>
      </div>
    </dialog>
  );
}
