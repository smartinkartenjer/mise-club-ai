"use client";

import Link from "next/link";

import { Loading } from "@/components/loading";
import { MealImage } from "@/components/meal-image";
import { useApi } from "@/lib/api";
import { money, shortDate } from "@/lib/format";
import type { Dinner } from "@/lib/types";

export default function OrdersPage() {
  const { data } = useApi<{ orders: Dinner[] }>("/api/orders");
  if (!data) return <Loading />;
  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Orders</h1>
      <p className="mt-2 text-stone">Each dinner becomes an order at its cut-off. Your latest 40 are here.</p>
      {data.orders.length === 0 && <p className="mt-4 text-stone">No orders yet. Your first one appears here after its cut-off.</p>}
      <ul className="my-6 border-t border-line">
        {data.orders.map((d) => (
          <li key={d.id} className="grid items-center gap-x-6 gap-y-2 border-b border-line py-4 sm:grid-cols-[150px_64px_minmax(0,1fr)_auto]">
            <p className="font-serif text-2xl font-semibold whitespace-nowrap">{shortDate(d.date)}</p>
            {d.recipe ? <MealImage src={d.recipe.image} name={d.recipe.name} className="size-16 rounded" sizes="64px" /> : <span />}
            <div className="min-w-0">
              <span className={`font-medium ${d.status === "delivered" ? "text-green" : ""}`}>{d.status_label}</span>
              <p className="truncate text-sm">{d.recipe?.name ?? "Waiting for a call from our team"}</p>
              <p className="text-sm text-stone">
                Order #{d.order_number} · {d.format_label} · {d.price_cents != null ? money(d.price_cents) : "not charged"}
              </p>
            </div>
            <Link href={`/orders/${d.id}`} className="font-medium sm:justify-self-end">
              View
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
