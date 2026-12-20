"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { FormatToggle } from "@/components/format-toggle";
import { Loading } from "@/components/loading";
import { MealImage } from "@/components/meal-image";
import { apiSend, refreshAll, useApi, useReference, useSession } from "@/lib/api";
import { longDate, money, timeLabel } from "@/lib/format";
import type { Dinner, Format, MenuRecipe, MenuResponse } from "@/lib/types";
import { btn } from "@/lib/ui";

const DOT: Record<string, string> = {
  chosen: "bg-green",
  upcoming: "border border-green bg-transparent",
  skipped: "bg-tomato",
};

export function MenuView() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const flash = useFlash();
  const { data: session } = useSession();
  const { data: ref } = useReference();
  const member = session?.member;

  const day = params.get("date") ?? "";
  const filters = params.getAll("f");
  const q = params.get("q") ?? "";
  const qs = new URLSearchParams();
  if (day) qs.set("date", day);
  filters.forEach((f) => qs.append("f", f));
  if (q) qs.set("q", q);
  const { data, mutate } = useApi<MenuResponse>(`/api/menu?${qs}`);
  const [busy, setBusy] = useState(false);

  function go(next: { date?: string; f?: string[]; q?: string }) {
    const p = new URLSearchParams();
    const d = next.date ?? data?.date ?? day;
    if (d) p.set("date", d);
    (next.f ?? filters).forEach((f) => p.append("f", f));
    const query = next.q ?? q;
    if (query) p.set("q", query);
    router.push(`${pathname}?${p}`, { scroll: false });
  }

  async function act(path: string, body?: unknown) {
    if (!data?.date) return;
    setBusy(true);
    try {
      const res = await apiSend<{ dinner: Dinner | null; message?: string }>(`/api/dinners/${data.date}/${path}`, body);
      if (res.dinner) await mutate({ ...data, dinner: res.dinner, can_add: false }, { revalidate: false });
      else await mutate(); // the night was removed: reload so "Add this night" comes back
      if (res.message) flash.show(res.message);
      refreshAll();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  if (!data) return <Loading />;
  if (!data.date) {
    return (
      <div className="mx-auto w-full max-w-[1240px] px-4 pt-10 pb-18 sm:px-6">
        <h1 className="text-5xl">Menu</h1>
        <p className="rounded-md border border-line bg-surface p-4">The next menus aren&apos;t out yet. They go live every Wednesday at 9am.</p>
      </div>
    );
  }

  const dinner = data.dinner;
  const canChoose = !!dinner && dinner.editable && dinner.status !== "skipped";
  const format: Format = dinner?.format ?? member?.default_format ?? "heat";

  return (
    <div
      className={`mx-auto grid w-full max-w-[1240px] gap-12 px-4 pt-10 pb-18 sm:px-6 ${member ? "lg:grid-cols-[minmax(0,1fr)_320px]" : ""}`}
    >
      <section className="min-w-0">
        <p className="eyebrow mb-2">Dinner menu</p>
        <h1 className="mb-5 text-[clamp(2rem,4vw,3.25rem)]">{longDate(data.date)}</h1>

        <nav aria-label="Choose a night" className="-mx-1 mb-2 flex gap-2 overflow-x-auto px-1 pb-2">
          {data.dates.map((d) => {
            const on = d.date === data.date;
            const dt = new Date(`${d.date}T12:00:00Z`);
            return (
              <button
                key={d.date}
                onClick={() => go({ date: d.date })}
                aria-current={on ? "date" : undefined}
                className={`relative flex min-w-[64px] shrink-0 cursor-pointer flex-col items-center rounded-md border px-3 py-2 ${
                  on ? "border-green bg-green text-paper" : "border-line-strong bg-surface"
                } ${d.is_open ? "" : "opacity-60"}`}
              >
                <span className="text-[0.7rem] font-semibold tracking-wider uppercase">
                  {dt.toLocaleDateString("en-AU", { weekday: "short", timeZone: "UTC" })}
                </span>
                <span className="font-serif text-xl font-semibold">{dt.getUTCDate()}</span>
                {d.mine && d.mine in DOT && (
                  <span aria-label={`Your dinner: ${d.mine}`} className={`mt-0.5 size-1.5 rounded-full ${on && d.mine === "chosen" ? "bg-paper" : DOT[d.mine]}`} />
                )}
              </button>
            );
          })}
        </nav>
        <p className="text-sm text-stone">
          {data.is_open ? `Choose or change until ${timeLabel(data.cutoff)}.` : "This night has closed. Dinners lock 2 days before, at 11:59pm."}
          {member && " Dots show your nights: filled when chosen, hollow when still to choose."}
        </p>

        <MenuTools key={q} q={q} filters={filters} labels={ref?.filters ?? {}} onSearch={(t) => go({ q: t })} onFilters={(f) => go({ f })} />

        {(q || filters.length > 0) && (
          <p className="-mt-3 mb-5 text-sm text-stone">
            {data.items.length} of {data.total_items} dinners{q && ` matching “${q}”`}.{" "}
            {data.items.length === 0 && "Try different words: search only finds exact words in dinner names. "}
            <button onClick={() => go({ f: [], q: "" })} className="cursor-pointer text-green underline">
              Clear
            </button>
          </p>
        )}

        <ul className="grid gap-6 sm:grid-cols-2">
          {data.items.map((r) => (
            <MealCard
              key={r.id}
              recipe={r}
              format={format}
              allergenNames={ref?.allergens ?? {}}
              action={
                member && canChoose ? (
                  dinner?.recipe?.id === r.id ? (
                    <button disabled={busy} onClick={() => act("clear")} className={btn("primary", "sm")} title="Click to un-choose">
                      Chosen ✓
                    </button>
                  ) : r.blocked_reason ? (
                    <span className="text-right text-sm font-medium text-tomato-dark">{r.blocked_reason}</span>
                  ) : (
                    <button disabled={busy} onClick={() => act("choose", { recipe_id: r.id })} className={btn("outline", "sm")}>
                      {dinner?.recipe ? "Choose instead" : "Choose"}
                    </button>
                  )
                ) : !member && data.is_open ? (
                  <Link href="/signup" className={btn("outline", "sm")}>
                    Choose
                  </Link>
                ) : null
              }
            />
          ))}
        </ul>
      </section>

      {member && (
        <aside aria-label="Your dinner" className="self-start border-t border-line pt-6 lg:sticky lg:top-6 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-8">
          <p className="eyebrow mt-2 text-stone">{longDate(data.date)}</p>
          <h2 className="mt-1 mb-4 text-3xl">Your dinner</h2>
          {!dinner ? (
            data.can_add ? (
              <>
                <p className="mb-4 text-stone">This isn&apos;t one of your regular nights.</p>
                <button disabled={busy} onClick={() => act("add")} className={btn("outline", "md", "w-full")}>
                  Add this night
                </button>
              </>
            ) : (
              <p className="text-stone">You don&apos;t have a dinner this night.</p>
            )
          ) : dinner.status === "skipped" ? (
            <>
              <p className="mb-4 text-stone">{dinner.skip_reason === "paused" ? "Your plan is paused this night." : "You've skipped this night."}</p>
              {dinner.editable && dinner.skip_reason !== "paused" && (
                <button disabled={busy} onClick={() => act("unskip")} className={btn("outline", "md", "w-full")}>
                  Unskip this night
                </button>
              )}
            </>
          ) : (
            <div className="grid gap-4">
              {dinner.recipe ? (
                <div className="flex items-center gap-3 rounded-md border border-line bg-surface p-2.5">
                  <MealImage src={dinner.recipe.image} name={dinner.recipe.name} className="size-16 shrink-0 rounded" sizes="64px" />
                  <span className="font-serif leading-tight font-semibold">{dinner.recipe.name}</span>
                </div>
              ) : (
                <p className="flex min-h-[84px] items-center justify-center rounded-md border-[1.5px] border-dashed border-line-strong px-4 text-center text-stone">
                  {dinner.editable ? "Choose one of tonight's 4 dinners" : "Chef's choice at the cut-off"}
                </p>
              )}
              <FormatToggle
                value={dinner.format}
                prices={dinner.recipe?.dinner_price}
                disabled={busy || !dinner.editable}
                onChange={(f) => act("format", { format: f })}
              />
              <p className="flex items-baseline justify-between">
                <span className="text-stone">
                  {dinner.serves} serve{dinner.serves > 1 ? "s" : ""}
                </span>
                <span className="font-serif text-2xl font-semibold">{dinner.price_cents != null ? money(dinner.price_cents) : "—"}</span>
              </p>
              {dinner.editable ? (
                <>
                  <button
                    disabled={busy}
                    onClick={() => act(dinner.extra ? "remove" : "skip")}
                    className="cursor-pointer text-left text-sm text-green underline"
                  >
                    {dinner.extra ? "Remove this night" : "Skip this night"}
                  </button>
                  <p className="text-sm text-stone">
                    No choice by {timeLabel(dinner.cutoff)} means Chef&apos;s choice, which always avoids your allergies.
                  </p>
                </>
              ) : (
                <p className="text-sm font-medium">{dinner.status_label}</p>
              )}
            </div>
          )}
          <Link href="/dinners" className="mt-6 inline-block font-medium">
            All my nights <span aria-hidden>→</span>
          </Link>
        </aside>
      )}
    </div>
  );
}

function MenuTools({
  q,
  filters,
  labels,
  onSearch,
  onFilters,
}: {
  q: string;
  filters: string[];
  labels: Record<string, string>;
  onSearch: (q: string) => void;
  onFilters: (f: string[]) => void;
}) {
  const [text, setText] = useState(q);
  const chip = "cursor-pointer rounded-full border px-4 py-2 text-[0.95rem]";
  return (
    <div className="mt-4 mb-7 flex flex-wrap items-center gap-5 border-y border-line py-5">
      <form
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          onSearch(text.trim());
        }}
        className="flex flex-[0_1_340px] items-center gap-2.5 rounded-md border border-line-strong bg-surface px-3.5 text-stone focus-within:outline-2 focus-within:outline-green"
      >
        <svg aria-hidden viewBox="0 0 24 24" width="18" height="18">
          <circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" />
          <path d="m20 20-4-4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <label htmlFor="search" className="sr-only">
          Search dinners
        </label>
        <input
          id="search"
          type="search"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Search dinners"
          className="!border-0 !bg-transparent !px-0 !py-3 focus:!outline-none"
        />
      </form>
      <div role="group" aria-label="Filters" className="flex flex-wrap gap-2.5">
        <button
          onClick={() => onFilters([])}
          aria-pressed={filters.length === 0}
          className={`${chip} ${filters.length === 0 ? "border-green bg-green text-paper" : "border-line-strong bg-surface"}`}
        >
          All
        </button>
        {Object.entries(labels).map(([key, label]) => {
          const on = filters.includes(key);
          return (
            <button
              key={key}
              aria-pressed={on}
              onClick={() => onFilters(on ? filters.filter((f) => f !== key) : [...filters, key])}
              className={`${chip} ${on ? "border-green bg-green text-paper" : "border-line-strong bg-surface"}`}
            >
              {label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function MealCard({
  recipe: r,
  format,
  allergenNames,
  action,
}: {
  recipe: MenuRecipe;
  format: Format;
  allergenNames: Record<string, string>;
  action: React.ReactNode;
}) {
  return (
    <li id={`r${r.id}`} className="flex scroll-mt-6 flex-col overflow-hidden rounded-md border border-line bg-surface">
      <MealImage src={r.image} name={r.name} className="aspect-[4/3]" sizes="(max-width: 640px) 100vw, 420px" />
      <div className="flex flex-1 flex-col gap-2 px-5 pt-4 pb-5">
        <p className="eyebrow text-green">{r.slot_label}</p>
        <h2 className="text-[1.35rem]">
          {r.name}
          {r.is_new && <span className="ml-1.5 inline-block rounded-full bg-tomato px-2.5 py-0.5 align-middle font-sans text-[0.7rem] font-semibold tracking-normal text-white">New</span>}
          {r.premium && <span className="ml-1.5 inline-block rounded-full bg-ink px-2.5 py-0.5 align-middle font-sans text-[0.7rem] font-semibold tracking-normal text-paper">Premium</span>}
        </h2>
        <p className="text-sm text-stone">{r.description}</p>
        <div className="flex flex-wrap items-center gap-2 text-[0.82rem]">
          <span className="inline-flex items-center gap-1.5 border-r border-line-strong pr-2">
            <svg aria-hidden viewBox="0 0 24 24" width="16" height="16">
              <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="2" />
              <path d="M12 7v5l3 2" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
            Heat 5–10 min · cook {r.minutes} min
          </span>
          {r.tags.map((t) => (
            <span key={t} className="rounded-full bg-leaf px-2.5 py-0.5 text-green-dark">{t}</span>
          ))}
          {r.spice >= 2 && (
            <span className="rounded-full bg-tomato-soft px-2.5 py-0.5 text-tomato-dark">{r.spice === 3 ? "Hot" : "Spicy"}</span>
          )}
        </div>
        <p className="text-[0.8rem]">
          <span className="text-stone">Contains:</span>{" "}
          {r.allergens.length ? r.allergens.map((a) => allergenNames[a] ?? a).join(", ") : "none of the major allergens"}
        </p>
        <div className="mt-auto flex items-center justify-between gap-2 pt-2">
          <span className="text-sm text-stone">
            {money(r.price_per_serve[format])} a serve · {format === "heat" ? "ready to heat" : "cook it yourself"}
          </span>
          {action}
        </div>
      </div>
    </li>
  );
}
