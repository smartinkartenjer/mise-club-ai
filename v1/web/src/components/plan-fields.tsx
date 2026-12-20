"use client";

import { money } from "@/lib/format";
import type { Format, Plan, Reference } from "@/lib/types";

export type PlanValue = { plan: Plan; default_format: Format; delivery_days: number[] };

/** Plan size, default format and regular nights: shared by sign-up and the account page. */
export function PlanFields({
  ref_,
  value,
  onChange,
  errors = {},
}: {
  ref_: Reference;
  value: PlanValue;
  onChange: (v: PlanValue) => void;
  errors?: Record<string, string>;
}) {
  const set = (patch: Partial<PlanValue>) => onChange({ ...value, ...patch });
  const serves = ref_.plans[value.plan].serves;
  const nights = value.delivery_days.length;
  const weekly = ref_.formats[value.default_format].price_per_serve * serves * nights;
  const option = "grid cursor-pointer grid-cols-[auto_1fr] gap-x-2.5 rounded-md border px-4 py-3";

  return (
    <>
      <fieldset>
        <legend className="mb-2.5 font-semibold">How many people per dinner?</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          {(["solo", "two", "family"] as const).map((key) => (
            <label key={key} className={`${option} ${value.plan === key ? "border-green bg-leaf" : "border-line-strong"}`}>
              <input type="radio" name="plan" checked={value.plan === key} onChange={() => set({ plan: key })} className="row-span-2 mt-1" />
              <strong>{ref_.plans[key].name}</strong>
              <span className="text-sm text-stone">
                {ref_.plans[key].serves} serve{ref_.plans[key].serves > 1 ? "s" : ""}
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2.5 font-semibold">How do you usually want dinner?</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          {(["heat", "kit"] as const).map((key) => (
            <label key={key} className={`${option} ${value.default_format === key ? "border-green bg-leaf" : "border-line-strong"}`}>
              <input
                type="radio"
                name="default_format"
                checked={value.default_format === key}
                onChange={() => set({ default_format: key })}
                className="row-span-2 mt-1"
              />
              <strong>{ref_.formats[key].name}</strong>
              <span className="text-sm text-stone">
                {money(ref_.formats[key].price_per_serve)} a serve · {key === "heat" ? "5–10 min to heat" : "15–40 min to cook"}
              </span>
            </label>
          ))}
        </div>
        <p className="mt-1.5 text-sm text-stone">You can switch any single dinner to the other way.</p>
      </fieldset>

      <fieldset>
        <legend className="mb-2.5 font-semibold">Your regular nights</legend>
        <div className="grid grid-cols-4 gap-2 sm:grid-cols-7">
          {ref_.weekdays.map((name, i) => {
            const on = value.delivery_days.includes(i);
            return (
              <label
                key={name}
                className={`cursor-pointer rounded-md border py-2.5 text-center text-sm font-medium ${
                  on ? "border-green bg-green text-paper" : "border-line-strong bg-paper"
                }`}
              >
                <input
                  type="checkbox"
                  className="sr-only"
                  checked={on}
                  onChange={() =>
                    set({ delivery_days: on ? value.delivery_days.filter((d) => d !== i) : [...value.delivery_days, i].sort() })
                  }
                />
                {name.slice(0, 3)}
              </label>
            );
          })}
        </div>
        <p className={`mt-1.5 text-sm ${nights < ref_.min_nights || errors.delivery_days ? "text-[#b3261e]" : "text-stone"}`}>
          {errors.delivery_days ??
            (nights < ref_.min_nights
              ? `Choose at least ${ref_.min_nights} nights.`
              : `${nights} nights a week · about ${money(weekly)} a week, delivery included. Skip or add any night.`)}
        </p>
      </fieldset>
    </>
  );
}
