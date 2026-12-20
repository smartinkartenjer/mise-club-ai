"use client";

import Link from "next/link";

import { MealImage } from "@/components/meal-image";
import { useApi, useReference } from "@/lib/api";
import { longDate, money } from "@/lib/format";
import type { MenuRecipe, Recipe } from "@/lib/types";
import { btn } from "@/lib/ui";

const STEPS = [
  { n: "01", title: "Pick your nights", text: "Any 3 to 7 nights a week. Skip a night, or add one, whenever you like." },
  { n: "02", title: "Choose dinner", text: "4 new dinners every night: meat, fish, vegetarian and a family favourite." },
  { n: "03", title: "Heat it or cook it", text: "Ready to heat in 5–10 minutes, or a kit to cook yourself. Delivered 4–7pm." },
];

export function HomeView() {
  const { data } = useApi<{ date: string | null; featured: (Recipe & Partial<MenuRecipe>)[] }>("/api/home");
  const { data: ref } = useReference();
  const heat = ref?.formats.heat.price_per_serve ?? 1450;
  const kit = ref?.formats.kit.price_per_serve ?? 1250;

  return (
    <>
      <section className="mx-auto grid w-full max-w-[1240px] items-center gap-12 px-4 py-12 sm:px-6 lg:grid-cols-[1.05fr_1fr]">
        <div className="grid items-center gap-7 sm:grid-cols-[auto_1fr]">
          <span
            aria-hidden
            className="hidden border-r border-line-strong pr-7 font-serif text-[clamp(9rem,18vw,17rem)] leading-[0.8] text-green sm:block"
          >
            7
          </span>
          <div>
            <h1 className="mb-4 text-[clamp(2.4rem,4.6vw,4.3rem)]">Dinner, any night you like.</h1>
            <p className="mb-6 text-xl">
              Chef-cooked dinners from a Sydney kitchen that runs every day. Ready to heat, or cook it yourself.
            </p>
            <Link href="/menu" className={btn("primary", "lg")}>
              See the menu <span aria-hidden>→</span>
            </Link>
          </div>
        </div>
        <div>
          {data?.date && <p className="eyebrow mb-3 text-stone">On the menu {longDate(data.date)}</p>}
          <div className="grid grid-cols-2 gap-5">
            {(data?.featured ?? Array.from({ length: 4 }, () => null)).map((r, i) =>
              r ? (
                <figure key={r.id}>
                  <MealImage src={r.image} name={r.name} className="aspect-square rounded-sm" priority sizes="(max-width: 1024px) 50vw, 280px" />
                  <figcaption className="eyebrow mt-2.5 text-center text-[0.7rem]">{r.name}</figcaption>
                </figure>
              ) : (
                <div key={i} className="aspect-square animate-pulse rounded-sm bg-line" />
              ),
            )}
          </div>
        </div>
      </section>

      <section
        id="how"
        aria-label="How it works"
        className="mx-auto grid w-full max-w-[1240px] border-y border-ink sm:grid-cols-2 lg:grid-cols-4"
      >
        {STEPS.map((s, i) => (
          <div key={s.n} className={`px-6 py-7 ${i > 0 ? "border-t border-line sm:border-t-0 sm:border-l sm:border-line-strong" : ""}`}>
            <span className="mb-2.5 block font-serif text-[3.2rem] leading-none text-green">{s.n}</span>
            <p className="eyebrow mb-2">{s.title}</p>
            <p className="text-sm text-stone">{s.text}</p>
          </div>
        ))}
        <div className="flex flex-col justify-center border-t border-line px-6 py-7 sm:border-l sm:border-line-strong lg:border-t-0">
          <p className="eyebrow">From</p>
          <p className="my-1 font-serif text-5xl leading-none text-tomato">{money(kit)}</p>
          <p className="eyebrow">a serve, delivered</p>
        </div>
      </section>

      <section id="pricing" className="mx-auto w-full max-w-[1240px] px-4 pt-14 pb-18 sm:px-6">
        <h2 className="text-2xl">One dinner a night, two ways to have it</h2>
        <div className="my-6 grid gap-6 sm:grid-cols-2">
          {[
            { name: "Ready to heat", price: heat, text: "Cooked in our kitchen that day and delivered chilled. On the table in 5–10 minutes." },
            { name: "Cook it yourself", price: kit, text: "Every ingredient, portioned, with a recipe card. 15–40 minutes of easy cooking." },
          ].map((p) => (
            <div key={p.name} className="rounded-md border border-line bg-surface p-7">
              <p className="eyebrow mb-2">{p.name}</p>
              <p className="mb-1.5 font-serif text-4xl font-semibold">
                {money(p.price)} <span className="font-sans text-base font-normal text-stone">a serve</span>
              </p>
              <p className="text-stone">{p.text}</p>
            </div>
          ))}
        </div>
        <p className="mb-3 text-sm text-stone">
          Choose Solo (1 serve), Two (2) or Family (4) per dinner. Switch any dinner between the two. Delivery is included; premium dinners
          are $3.00 more a serve. Change or skip any night until 11:59pm two days before.
        </p>
        <Link href="/signup" className="font-semibold underline underline-offset-4">
          Start your plan <span aria-hidden>→</span>
        </Link>
      </section>
    </>
  );
}
