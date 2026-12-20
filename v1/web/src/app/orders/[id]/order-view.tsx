"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { Loading } from "@/components/loading";
import { MealImage } from "@/components/meal-image";
import { useApi } from "@/lib/api";
import { longDate, money, shortDate, timeLabel } from "@/lib/format";
import type { Dinner, Member, OrderStep } from "@/lib/types";
import { btn, linkGreen } from "@/lib/ui";

const HEADLINES: Record<string, string> = {
  held: "Your dinner is on hold",
  locked: "We're preparing your dinner",
  packed: "Your dinner is packed",
  out_for_delivery: "Your dinner is out for delivery",
  delivered: "Your dinner was delivered",
};

type OrderResponse = { dinner: Dinner; steps: OrderStep[]; is_today: boolean; member: Member };

export function OrderView() {
  const { id } = useParams<{ id: string }>();
  const { data, error } = useApi<OrderResponse>(`/api/orders/${id}`);

  if (error && error.status !== 401) {
    return (
      <div className="mx-auto max-w-[720px] px-4 pt-10 sm:px-6">
        <h1 className="text-4xl">We couldn&apos;t find that order</h1>
        <Link href="/orders" className={linkGreen}>See all orders</Link>
      </div>
    );
  }
  if (!data) return <Loading />;
  const { dinner, steps, is_today, member } = data;
  const r = dinner.recipe;

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-10 pb-18 sm:px-6">
      <p className="eyebrow mb-2 text-green">Order #{dinner.order_number} · {longDate(dinner.date)}</p>
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">{HEADLINES[dinner.status]}</h1>

      {dinner.status === "held" ? (
        <p className="my-6 rounded-md border border-tomato bg-surface p-4">
          None of this night&apos;s 4 dinners suit your allergies and diet, so we haven&apos;t charged you. Our team will call you before the
          day.
        </p>
      ) : (
        <ol className="mt-2 mb-8 grid gap-5 border-b border-line py-8 sm:grid-cols-3 sm:gap-0">
          {steps.map((s, i) => (
            <li key={s.label} className="relative grid grid-cols-[34px_1fr] gap-x-3.5 sm:block sm:text-center">
              {i > 0 && (
                <span
                  aria-hidden
                  className={`absolute top-4 right-1/2 hidden h-[3px] w-full sm:block ${s.done || s.current ? "bg-green" : "bg-line"}`}
                />
              )}
              <span
                aria-hidden
                className={`relative z-10 inline-grid size-[34px] place-items-center rounded-full font-bold text-white ${
                  s.done ? "bg-green" : s.current ? "bg-tomato" : "bg-[#cfccc4]"
                }`}
              >
                {s.done && "✓"}
              </span>
              <div>
                <p className="mt-1 text-lg font-semibold sm:mt-3">
                  {s.label}
                  {s.current && <span className="sr-only"> (current step)</span>}
                </p>
                <p className="text-sm text-stone">{s.done || s.current ? timeLabel(s.at) : `Expected ${timeLabel(s.at)}`}</p>
              </div>
            </li>
          ))}
        </ol>
      )}

      <div className="grid gap-12 lg:grid-cols-[minmax(0,1.6fr)_minmax(280px,1fr)]">
        <section>
          <h2 className="mb-3 text-2xl">Tonight&apos;s dinner</h2>
          {r && (
            <div className="grid gap-6 border-t border-line pt-4 sm:grid-cols-[220px_1fr]">
              <MealImage src={r.image} name={r.name} className="aspect-[4/3] rounded" sizes="220px" />
              <div>
                <h3 className="mb-1 text-2xl">{r.name}</h3>
                <p className="mb-3 text-stone">{r.description}</p>
                <p className="text-sm">
                  {dinner.format_label} · {dinner.serves} serve{dinner.serves > 1 ? "s" : ""}
                  {dinner.chef_choice && " · Chef's choice"}
                </p>
                <p className="mt-1 text-sm text-stone">
                  {dinner.format === "heat" ? "Heat in the oven or microwave for 5–10 minutes." : `About ${r.minutes} minutes to cook. Recipe card in the bag.`}
                </p>
              </div>
            </div>
          )}
        </section>
        <aside className="grid gap-4 self-start rounded-md border border-line bg-surface p-7">
          <p className="font-serif text-[2.2rem] leading-tight font-semibold">
            {dinner.status === "delivered" ? "Delivered" : is_today ? "Arriving today 4–7pm" : `Arriving ${shortDate(dinner.date)}, 4–7pm`}
          </p>
          <ul className="border-t border-line">
            <li className="flex items-center gap-3.5 border-b border-line py-3.5">
              <svg aria-hidden viewBox="0 0 24 24" width="20" height="20" className="text-green">
                <path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11Z" fill="none" stroke="currentColor" strokeWidth="1.8" />
                <circle cx="12" cy="10" r="2.5" fill="none" stroke="currentColor" strokeWidth="1.8" />
              </svg>
              {member.suburb} NSW
            </li>
            <li className="flex items-center gap-3.5 border-b border-line py-3.5">
              <svg aria-hidden viewBox="0 0 24 24" width="20" height="20" className="text-green">
                <rect x="6" y="3" width="12" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" />
                <circle cx="14.5" cy="12" r="1" fill="currentColor" />
              </svg>
              Leave at: {member.leave_at}
            </li>
            <li className="border-b border-line py-3.5">{dinner.price_cents != null ? `Total ${money(dinner.price_cents)}` : "Not charged"}</li>
          </ul>
          <Link href={`/contact?topic=${dinner.status === "delivered" ? "missing_item" : "delivery"}`} className={btn("outline")}>
            Contact us
          </Link>
        </aside>
      </div>
    </div>
  );
}
