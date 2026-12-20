"use client";

import Link from "next/link";
import { useState } from "react";

import { useChat } from "@/components/chat/chat-provider";
import { MealImage } from "@/components/meal-image";
import { apiSend, refreshAll, useSession } from "@/lib/api";
import { longDate } from "@/lib/format";
import type { Recipe } from "@/lib/types";
import { btn } from "@/lib/ui";

const CHIPS = ["Pick my dinners this week", "Something quick and vegetarian", "Skip Friday", "I'd like to pause for two weeks"];

// Public demo credentials (also printed on the login page).
const DEMO = { email: "sam.taylor@example.com", password: "mise-demo" };

/** The top of the home page: ask for dinner in your own words. Submitting opens the chat
 * lightbox and sends the message; logged out, it first logs in as the demo member. */
export function ChatHero({ date, featured }: { date: string | null; featured: Recipe[] | undefined }) {
  const { data: session } = useSession();
  const { openChat } = useChat();
  const member = session?.member ?? null;
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function ask(message?: string) {
    const t = message?.trim() || undefined;
    if (busy || session === undefined) return; // buttons stay enabled so focus can return to them
    if (member) {
      setText("");
      openChat(t);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await apiSend("/api/login", DEMO);
      await refreshAll();
      setText("");
      openChat(t);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="border-b border-line bg-[radial-gradient(120%_80%_at_0%_0%,var(--color-leaf)_0%,transparent_55%)]">
      <div className="mx-auto grid w-full max-w-[1240px] items-center gap-10 px-4 pt-10 pb-14 sm:px-6 lg:grid-cols-[1.08fr_1fr] lg:gap-14 lg:pt-16 lg:pb-20">
        <div className="min-w-0">
          <p className="eyebrow mb-4 text-green">{member ? `Good to see you, ${member.first_name}` : "Sydney dinners, sorted by asking"}</p>
          <h1 className="mb-5 text-[clamp(2.3rem,5vw,4.1rem)]">Tell us what you feel like. We&apos;ll sort the week&apos;s dinners.</h1>
          <p className="mb-7 max-w-[52ch] text-lg text-stone sm:text-xl">
            Chef-cooked dinners from a Sydney kitchen, on the nights you choose. Ask in your own words to pick, swap, skip or pause. Nothing changes until
            you say OK.
          </p>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void ask(text);
            }}
            className="rounded-2xl border border-line-strong/50 bg-surface p-2 shadow-[0_12px_40px_-12px_rgb(31_77_58/0.28)] focus-within:border-green"
          >
            <label htmlFor="hero-ask" className="sr-only">
              Ask the dinner helper
            </label>
            <div className="flex items-center gap-2.5 px-3 pt-1">
              <span aria-hidden className="text-lg text-green">
                ✦
              </span>
              <input
                id="hero-ask"
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Ask for dinners, swap a night, skip Friday…"
                autoComplete="off"
                maxLength={2000}
                className="border-0! bg-transparent! px-0! py-3! text-lg outline-none focus-visible:outline-none"
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2 pl-3">
              <p className="text-sm text-stone">{member ? "Opens the dinner helper" : "No sign-up: you'll chat as our sample member"}</p>
              <button aria-disabled={busy || session === undefined} className={btn("primary", "md", "ml-auto shrink-0 rounded-xl")}>
                {busy ? "Opening…" : member ? "Ask Mise" : "Try the demo as Sam"} <span aria-hidden>→</span>
              </button>
            </div>
          </form>

          <ul aria-label="Try asking" className="mt-4 flex flex-wrap gap-2">
            {CHIPS.map((c) => (
              <li key={c}>
                <button
                  type="button"
                  aria-disabled={busy || session === undefined}
                  onClick={() => void ask(c)}
                  className="cursor-pointer rounded-full border border-line-strong/60 bg-surface/80 px-3.5 py-2 text-sm transition-colors hover:border-green hover:bg-leaf hover:text-green"
                >
                  {c}
                </button>
              </li>
            ))}
          </ul>

          {error && (
            <p role="alert" className="mt-3 text-sm text-tomato-dark">
              {error}
            </p>
          )}
          <p className="mt-5 text-sm text-stone">
            {member ? (
              <>
                Or browse <Link href="/menu">the full menu</Link> and <Link href="/dinners">your dinners</Link>.
              </>
            ) : (
              <>Demo account · made-up data · AI replies by Claude Haiku</>
            )}
          </p>
        </div>

        <Collage date={date} featured={featured} />
      </div>
    </section>
  );
}

/** Real dinners from tonight's menu, with a glimpse of what asking looks like. */
function Collage({ date, featured }: { date: string | null; featured: Recipe[] | undefined }) {
  const four = featured?.slice(0, 4);
  const pick = four?.[1] ?? four?.[0];
  return (
    <figure className="relative min-w-0 pb-10 sm:pb-12">
      <div className="grid aspect-[5/4] grid-cols-[1.25fr_1fr] grid-rows-2 gap-3 sm:gap-4">
        {[0, 1, 2].map((i) => {
          const r = four?.[i];
          const cls = `${i === 0 ? "row-span-2" : ""} rounded-2xl shadow-md`;
          return r ? (
            <MealImage key={r.id} src={r.image} name={r.name} className={cls} priority sizes={i === 0 ? "(max-width: 1024px) 55vw, 340px" : "(max-width: 1024px) 45vw, 260px"} />
          ) : (
            <div key={i} className={`${cls} animate-pulse bg-line`} />
          );
        })}
      </div>
      {pick && (
        <div className="absolute right-3 bottom-0 left-3 max-w-[340px] animate-rise rounded-2xl border border-line bg-surface p-3.5 shadow-xl motion-reduce:animate-none sm:left-6">
          <p className="mb-2 ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-green px-3 py-1.5 text-sm text-paper">Something easy for {date ? longDate(date).split(" ")[0] : "tonight"}?</p>
          <div className="flex items-center gap-3">
            <MealImage src={pick.image} name="" className="size-12 shrink-0 rounded-lg" sizes="48px" />
            <p className="min-w-0 text-sm leading-snug">
              <span className="font-medium">{pick.name}</span>
              <span className="block text-stone">
                {pick.minutes} min · {pick.cuisine}
              </span>
            </p>
          </div>
        </div>
      )}
      <figcaption className="sr-only">{date ? `On the menu ${longDate(date)}` : "Dinners on the menu"}</figcaption>
    </figure>
  );
}
