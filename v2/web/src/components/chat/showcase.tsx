"use client";

import { MealImage } from "@/components/meal-image";
import { useApi } from "@/lib/api";
import { longDate, shortDate } from "@/lib/format";
import type { ChatPayload, Recipe, Showcase, ShowcaseItem } from "@/lib/types";
import { btn } from "@/lib/ui";

import type { OnAction } from "./messages";

const SPICE = ["Not spicy", "Mild", "Medium heat", "Hot"];
const FORMAT = { heat: "Ready to heat", kit: "Cook it yourself" };
const rise = "animate-rise motion-reduce:animate-none";

/** The showcase of the latest message that has one, with its key (so a new one animates in). */
export function latestShowcase(data: ChatPayload | undefined): { key: number; showcase: Showcase } | null {
  const msgs = data?.messages ?? [];
  for (let i = msgs.length - 1; i >= 0; i--) {
    const s = msgs[i].data?.showcase;
    if (s && Array.isArray(s.items)) return { key: msgs[i].id, showcase: s };
  }
  return null;
}

/** Where a "confirm" showcase stands, read from its proposal card so both stay in step. */
function proposalStatus(data: ChatPayload | undefined, actionId: number | null) {
  if (actionId == null) return "pending";
  for (const m of data?.messages ?? []) {
    for (const c of m.data?.cards ?? []) {
      if (c.type === "proposal" && c.action_id === actionId) return c.status;
    }
  }
  return "pending";
}

function nightOf(it: ShowcaseItem) {
  return it.night ? shortDate(it.night) : null;
}

function facts(it: ShowcaseItem) {
  return [it.cuisine, it.minutes ? `${it.minutes} min` : null, SPICE[it.spice] ?? null].filter(Boolean).join(" · ");
}

type Props = { data: ChatPayload | undefined; busy: boolean; onAction: OnAction };

/** Desktop: the big left-hand panel of the lightbox. */
export function ShowcasePanel({ data, busy, onAction }: Props) {
  const latest = latestShowcase(data);
  return (
    <section aria-label="Dinners in this chat" className="flex min-h-0 flex-1 flex-col overflow-y-auto bg-paper-deep">
      {latest ? (
        <ShowcaseBody key={latest.key} showcase={latest.showcase} status={proposalStatus(data, latest.showcase.action_id)} busy={busy} onAction={onAction} />
      ) : (
        <EmptyShowcase />
      )}
    </section>
  );
}

function ShowcaseBody({ showcase, status, busy, onAction }: { showcase: Showcase; status: string; busy: boolean; onAction: OnAction }) {
  // A confirm showcase whose proposal was confirmed reads as locked in; a cancelled one says so.
  const mode = showcase.mode === "confirm" && status === "confirmed" ? "confirmed" : showcase.mode;
  const cancelled = showcase.mode === "confirm" && status === "cancelled";
  const title = mode === "confirm" ? "Confirm your dinners" : mode === "confirmed" ? "Locked in" : showcase.title;

  return (
    <div className={`flex min-h-full flex-col px-8 pt-7 pb-8 ${rise}`}>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow mb-1.5 text-stone">
            {mode === "browse" ? "Dinners to look at" : mode === "confirm" ? (cancelled ? "Not changed" : "Waiting for your OK") : "Your week"}
          </p>
          <h3 className="flex items-center gap-2.5 text-[1.9rem]">
            {title}
            {mode === "confirmed" && (
              <span className="rounded-full bg-green px-2.5 py-0.5 font-sans text-sm font-semibold text-paper">
                <span aria-hidden>✓</span> Confirmed
              </span>
            )}
          </h3>
        </div>
        {showcase.items.length > 0 && (
          <p className="text-sm text-stone">
            {showcase.items.length} dinner{showcase.items.length === 1 ? "" : "s"}
          </p>
        )}
      </div>

      {showcase.items.length === 0 ? (
        <p className="text-stone">Nothing to show for this one.</p>
      ) : mode === "browse" ? (
        <ul className="grid grid-cols-2 gap-5 xl:gap-6">
          {showcase.items.map((it, i) => (
            <BrowseCard key={`${it.recipe_id}-${it.night ?? i}`} it={it} index={i} />
          ))}
        </ul>
      ) : (
        <ul className="grid gap-4">
          {showcase.items.map((it, i) => (
            <NightRow key={`${it.recipe_id}-${it.night ?? i}`} it={it} index={i} locked={mode === "confirmed"} faded={cancelled} />
          ))}
        </ul>
      )}

      {mode === "confirm" && showcase.action_id != null && !cancelled && (
        <div className="sticky bottom-0 -mx-8 mt-6 -mb-8 flex flex-wrap items-center gap-3 border-t border-line bg-paper-deep/95 px-8 py-4 backdrop-blur">
          <button disabled={busy} onClick={() => onAction(`/api/chat/actions/${showcase.action_id}/confirm`)} className={btn("primary", "md")}>
            Confirm {showcase.items.length > 1 ? `all ${showcase.items.length}` : "dinner"}
          </button>
          <button disabled={busy} onClick={() => onAction(`/api/chat/actions/${showcase.action_id}/cancel`)} className={btn("ghost", "md")}>
            Cancel
          </button>
          <p className="text-sm text-stone">Nothing changes until you confirm.</p>
        </div>
      )}
      {cancelled && <p className="mt-5 text-sm text-stone">You cancelled these, so your dinners stay as they were.</p>}
    </div>
  );
}

function BrowseCard({ it, index }: { it: ShowcaseItem; index: number }) {
  const night = nightOf(it);
  return (
    <li
      className={`group overflow-hidden rounded-xl border border-line bg-surface shadow-sm ${rise} ${it.blocked ? "opacity-60" : ""}`}
      style={{ animationDelay: `${index * 60}ms` }}
    >
      <div className="relative">
        <MealImage
          src={it.image}
          name={it.name}
          className={`aspect-[4/3] ${it.blocked ? "grayscale" : ""}`}
          sizes="(min-width: 1280px) 360px, 30vw"
        />
        {night && (
          <span className="absolute top-3 left-3 rounded-full bg-surface/95 px-2.5 py-1 text-xs font-semibold shadow-sm">{night}</span>
        )}
      </div>
      <div className="p-4">
        <p className="font-serif text-lg leading-snug font-semibold">{it.name}</p>
        <p className="mt-1 text-sm text-stone">{facts(it)}</p>
        <Tags tags={it.tags} />
        {it.blocked ? (
          <p className="mt-2.5 text-sm font-medium text-tomato-dark">{it.blocked}</p>
        ) : (
          it.reasons.length > 0 && <p className="mt-2.5 line-clamp-2 text-sm">{it.reasons.join(" · ")}</p>
        )}
      </div>
    </li>
  );
}

function NightRow({ it, index, locked, faded }: { it: ShowcaseItem; index: number; locked: boolean; faded: boolean }) {
  const night = nightOf(it);
  return (
    <li
      className={`grid grid-cols-[minmax(0,15rem)_minmax(0,1fr)] overflow-hidden rounded-xl border bg-surface shadow-sm ${
        locked ? "border-green" : "border-line"
      } ${faded ? "opacity-60" : ""} ${rise}`}
      style={{ animationDelay: `${index * 70}ms` }}
    >
      <MealImage src={it.image} name={it.name} className="aspect-[4/3] h-full" sizes="240px" />
      <div className="flex min-w-0 flex-col justify-center gap-1 p-5">
        <p className="eyebrow flex items-center gap-2 text-green">
          {night ?? "Dinner"}
          {locked && <span aria-label="locked in">✓</span>}
        </p>
        <p className="font-serif text-xl leading-snug font-semibold">{it.name}</p>
        <p className="text-sm text-stone">
          {facts(it)}
          {it.format ? ` · ${FORMAT[it.format]}` : ""}
        </p>
        {it.reasons.length > 0 && <p className="mt-1 text-sm">{it.reasons.join(" · ")}</p>}
        {it.blocked && <p className="mt-1 text-sm font-medium text-tomato-dark">{it.blocked}</p>}
      </div>
    </li>
  );
}

function Tags({ tags }: { tags: string[] }) {
  if (!tags.length) return null;
  return (
    <ul className="mt-2.5 flex flex-wrap gap-1.5">
      {tags.slice(0, 4).map((t) => (
        <li key={t} className="rounded-full bg-leaf px-2 py-0.5 text-xs text-green">
          {t}
        </li>
      ))}
    </ul>
  );
}

/** Before the helper has shown any dinners: tonight's menu, and a hint. */
function EmptyShowcase() {
  const { data } = useApi<{ date: string | null; featured: Recipe[] }>("/api/home");
  const featured = data?.featured ?? [];
  return (
    <div className={`flex min-h-full flex-col px-8 pt-7 pb-8 ${rise}`}>
      <p className="eyebrow mb-1.5 text-stone">{data?.date ? `On the menu ${longDate(data.date)}` : "On the menu"}</p>
      <h3 className="mb-2 text-[1.9rem]">Dinners will show up here</h3>
      <p className="mb-6 max-w-[46ch] text-stone">Ask for picks, a swap or something quick, and the dinners we talk about appear here, big enough to choose from.</p>
      <ul className="grid grid-cols-2 gap-5">
        {featured.slice(0, 4).map((r, i) => (
          <li key={r.id} className={`overflow-hidden rounded-xl border border-line bg-surface shadow-sm ${rise}`} style={{ animationDelay: `${i * 60}ms` }}>
            <MealImage src={r.image} name={r.name} className="aspect-[4/3]" sizes="(min-width: 1280px) 360px, 30vw" />
            <div className="p-4">
              <p className="font-serif text-lg leading-snug font-semibold">{r.name}</p>
              <p className="mt-1 text-sm text-stone">
                {r.cuisine} · {r.minutes} min
              </p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Phones: a compact, swipeable strip above the chat. Hidden until the helper shows dinners. */
export function ShowcaseStrip({ data }: { data: ChatPayload | undefined }) {
  const latest = latestShowcase(data);
  if (!latest || latest.showcase.items.length === 0) return null;
  const { showcase } = latest;
  const status = proposalStatus(data, showcase.action_id);
  const confirmed = showcase.mode === "confirmed" || (showcase.mode === "confirm" && status === "confirmed");
  const label =
    showcase.mode === "browse"
      ? showcase.title
      : confirmed
        ? "Locked in ✓"
        : status === "cancelled"
          ? "Not changed"
          : "Confirm your dinners below";
  return (
    <section key={latest.key} aria-label="Dinners in this chat" className={`border-b border-line bg-paper-deep py-3 ${rise}`}>
      <p className="eyebrow mb-2 px-4 text-stone">{label}</p>
      <ul className="flex snap-x gap-3 overflow-x-auto px-4 pb-1 [scrollbar-width:none]">
        {showcase.items.map((it, i) => (
          <li key={`${it.recipe_id}-${it.night ?? i}`} className={`w-36 shrink-0 snap-start ${it.blocked ? "opacity-60" : ""}`}>
            <div className="relative">
              <MealImage src={it.image} name={it.name} className={`aspect-[4/3] rounded-lg ${it.blocked ? "grayscale" : ""}`} sizes="144px" />
              {nightOf(it) && (
                <span className="absolute top-1.5 left-1.5 rounded-full bg-surface/95 px-1.5 py-0.5 text-[0.68rem] font-semibold">{nightOf(it)}</span>
              )}
            </div>
            <p className="mt-1.5 line-clamp-2 text-xs leading-snug font-medium">{it.name}</p>
            {it.blocked && <p className="text-[0.68rem] text-tomato-dark">{it.blocked}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}
