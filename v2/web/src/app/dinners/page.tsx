"use client";

import Link from "next/link";
import { useRef, useState } from "react";

import { useFlash } from "@/components/flash";
import { FormatToggle } from "@/components/format-toggle";
import { Loading } from "@/components/loading";
import { MealImage } from "@/components/meal-image";
import { apiSend, refreshAll, useApi, useSession } from "@/lib/api";
import { longDate, money, shortDate, timeLabel } from "@/lib/format";
import type { Dinner, Night } from "@/lib/types";
import { btn, linkGreen } from "@/lib/ui";

export default function DinnersPage() {
  const { data: session } = useSession();
  const { data, mutate } = useApi<{ nights: Night[] }>("/api/dinners");
  const flash = useFlash();
  const [busy, setBusy] = useState<string | null>(null);

  async function act(day: string, path: string, body?: unknown) {
    setBusy(day);
    try {
      const res = await apiSend<{ dinner: Dinner | null; message?: string }>(`/api/dinners/${day}/${path}`, body);
      if (res.message) flash.show(res.message);
      await mutate();
      refreshAll();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(null);
    }
  }

  if (!data || !session?.member) return <Loading />;
  const member = session.member;
  const weeks = [data.nights.slice(0, 7), data.nights.slice(7)];
  const booked = data.nights.filter((n) => n.dinner && n.dinner.status !== "skipped" && n.dinner.status !== "delivered");
  const toChoose = booked.filter((n) => n.dinner?.status === "upcoming" && n.dinner.editable && n.menu_live).length;
  const total = booked.reduce((s, n) => s + (n.dinner?.price_cents ?? 0), 0);

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">My dinners</h1>
      <p className="mt-2 text-stone">
        Your next 14 nights. Change, skip or add a night until 11:59pm two days before it. Every change saves as soon as you make it.{" "}
        <Link href="/account">Change your regular nights</Link>
      </p>

      <dl className="my-6 grid gap-4 sm:grid-cols-3">
        {[
          ["Dinners booked", String(booked.length)],
          ["Still to choose", String(toChoose)],
          ["Chosen so far", total ? money(total) : "—"],
        ].map(([k, v]) => (
          <div key={k} className="rounded-md border border-line bg-surface px-5 py-4">
            <dt className="eyebrow text-stone">{k}</dt>
            <dd className="mt-1 font-serif text-3xl font-semibold">{v}</dd>
          </div>
        ))}
      </dl>
      {member.status === "paused" && member.paused_until && (
        <p className="mb-4 rounded-md border border-line bg-surface p-4">
          Your plan is paused until {longDate(member.paused_until)}. <Link href="/account#pause">Resume early</Link>
        </p>
      )}

      {weeks.map((nights, i) => (
        <section key={i} className="mt-8">
          <h2 className="mb-2 text-2xl">{i === 0 ? "This week" : "Next week"}</h2>
          <ul className="border-t border-line">
            {nights.map((n) => (
              <NightRow key={n.date} night={n} busy={busy === n.date} act={(p, b) => act(n.date, p, b)} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function NightRow({ night, busy, act }: { night: Night; busy: boolean; act: (path: string, body?: unknown) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const d = night.dinner;

  let status: React.ReactNode;
  if (!d) status = <span className="text-stone">{night.regular ? "No dinner" : "Not one of your nights"}</span>;
  else if (d.status === "skipped") status = <span className="font-medium text-tomato">⊘ {d.skip_reason === "paused" ? "Paused" : "Skipped"}</span>;
  else if (d.status === "chosen") status = <span className="font-medium text-green">✓ Dinner chosen</span>;
  else if (d.status === "upcoming")
    status = <span className="font-medium">○ {night.menu_live ? "Choose your dinner" : `Menu out ${timeLabel(night.menu_live_at)}`}</span>;
  else status = <span className="font-medium">{d.status_label}</span>;

  const live = d && d.status !== "skipped";
  return (
    <li className={`grid items-center gap-x-6 gap-y-3 border-b border-line py-4 md:grid-cols-[150px_minmax(0,1fr)_230px_auto] ${!d ? "opacity-70" : ""}`}>
      <div>
        <p className="font-serif text-2xl font-semibold whitespace-nowrap">{shortDate(night.date)}</p>
        {d?.extra && <p className="text-xs text-stone">Added night</p>}
      </div>
      <div className="flex min-w-0 items-center gap-3">
        {live && d.recipe && <MealImage src={d.recipe.image} name={d.recipe.name} className="size-14 shrink-0 rounded" sizes="56px" />}
        <div className="min-w-0">
          {status}
          {live && d.recipe && (
            <p className="truncate text-sm">
              {d.recipe.name}
              {d.chef_choice && <span className="text-stone"> · Chef&apos;s choice</span>}
            </p>
          )}
          {d?.editable && <p className="text-xs text-stone">Change until {timeLabel(night.cutoff)}</p>}
        </div>
      </div>
      <div>
        {live && d.editable ? (
          <FormatToggle size="sm" value={d.format} disabled={busy} onChange={(f) => act("format", { format: f })} />
        ) : live ? (
          <p className="text-sm text-stone">
            {d.format_label}
            {d.price_cents != null && ` · ${money(d.price_cents)}`}
          </p>
        ) : null}
        {live && d.editable && d.price_cents != null && <p className="mt-1 text-right text-sm text-stone">{money(d.price_cents)}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2.5 md:justify-end">
        {!d ? (
          night.can_add && (
            <button disabled={busy} onClick={() => act("add")} className={btn("ghost", "sm")}>
              + Add this night
            </button>
          )
        ) : d.editable ? (
          d.status === "skipped" ? (
            d.skip_reason !== "paused" && (
              <>
                <button disabled={busy} onClick={() => act("unskip")} className={linkGreen}>
                  Unskip
                </button>
                {d.extra && (
                  <>
                    <span className="text-line-strong">/</span>
                    <button disabled={busy} onClick={() => act("remove")} className={linkGreen}>
                      Remove
                    </button>
                  </>
                )}
              </>
            )
          ) : d.extra ? (
            <>
              {night.menu_live && (
                <>
                  <Link href={`/menu?date=${night.date}`} className="font-medium">
                    {d.recipe ? "Change" : "Choose"}
                  </Link>
                  <span className="text-line-strong">/</span>
                </>
              )}
              <button disabled={busy} onClick={() => act("remove")} className={linkGreen}>
                Remove
              </button>
            </>
          ) : (
            <>
              {night.menu_live && (
                <>
                  <Link href={`/menu?date=${night.date}`} className="font-medium">
                    {d.recipe ? "Change" : "Choose"}
                  </Link>
                  <span className="text-line-strong">/</span>
                </>
              )}
              <button onClick={() => dialog.current?.showModal()} className={linkGreen}>
                Skip
              </button>
              <dialog
                ref={dialog}
                aria-labelledby={`skip-${night.date}`}
                className="m-auto w-[calc(100%-32px)] max-w-[480px] rounded-[10px] bg-paper p-9 text-center shadow-2xl"
              >
                <h2 id={`skip-${night.date}`} className="mb-3 text-[1.8rem]">
                  Skip {longDate(night.date)}?
                </h2>
                <p>You won&apos;t be charged for this dinner. You can unskip until {timeLabel(night.cutoff)}.</p>
                <div className="mt-5 flex flex-wrap justify-center gap-3.5">
                  <button onClick={() => dialog.current?.close()} className={btn("outline")}>
                    Keep it
                  </button>
                  <button
                    onClick={() => {
                      dialog.current?.close();
                      act("skip");
                    }}
                    className={btn("primary")}
                  >
                    Skip this night
                  </button>
                </div>
              </dialog>
            </>
          )
        ) : d.state === "locked" || d.state === "held" ? (
          <Link href={`/orders/${d.id}`} className="font-medium">
            Track
          </Link>
        ) : null}
      </div>
    </li>
  );
}
