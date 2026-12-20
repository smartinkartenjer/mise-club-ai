"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { PlanFields, type PlanValue } from "@/components/plan-fields";
import { ApiError, apiSend, refreshAll, useReference } from "@/lib/api";
import { btn, card } from "@/lib/ui";

type Details = {
  first_name: string;
  last_name: string;
  email: string;
  password: string;
  address_line: string;
  suburb: string;
  leave_at: string;
  diet: "none" | "vegetarian";
  allergens: string[];
};

export default function SignupPage() {
  const { data: ref } = useReference();
  const router = useRouter();
  const flash = useFlash();
  const [plan, setPlan] = useState<PlanValue>({ plan: "two", default_format: "heat", delivery_days: [0, 1, 2, 3, 4] });
  const [form, setForm] = useState<Details>({
    first_name: "", last_name: "", email: "", password: "", address_line: "", suburb: "",
    leave_at: "Front door", diet: "none", allergens: [],
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState({ email: "", postcode: "" });

  const set = <K extends keyof Details>(key: K, value: Details[K]) => setForm((f) => ({ ...f, [key]: value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiSend<{ message: string }>("/api/signup", { ...form, ...plan });
      await refreshAll();
      flash.show(res.message, "info", "/dinners");
      router.push("/dinners");
    } catch (err) {
      setErrors(err instanceof ApiError ? err.errors : {});
      flash.show((err as Error).message, "error");
      setBusy(false);
    }
  }

  async function joinWaitlist(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiSend<{ message: string }>("/api/waitlist", wait);
      flash.show(res.message);
      setWait({ email: "", postcode: "" });
    } catch (err) {
      flash.show((err as Error).message, "error");
    }
  }

  if (!ref) return <Loading />;

  const field = (key: keyof Details, label: string, type = "text", autoComplete?: string) => (
    <label className="grid gap-1.5">
      <span className="font-medium">{label}</span>
      <input
        type={type}
        autoComplete={autoComplete}
        value={form[key] as string}
        onChange={(e) => set(key, e.target.value as never)}
        aria-invalid={!!errors[key]}
      />
      {errors[key] && <em className="text-sm text-[#b3261e] not-italic">{errors[key]}</em>}
    </label>
  );

  return (
    <div className="mx-auto w-full max-w-[760px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Start your plan</h1>
      <p className="text-stone">Dinner on the nights you choose, delivered 4–7pm. Skip or add any night.</p>
      <form onSubmit={submit} noValidate className={`${card} my-6 grid gap-6`}>
        <PlanFields ref_={ref} value={plan} onChange={setPlan} errors={errors} />
        <div className="grid gap-4 sm:grid-cols-2">
          {field("first_name", "First name", "text", "given-name")}
          {field("last_name", "Last name", "text", "family-name")}
        </div>
        {field("email", "Email", "email", "email")}
        {field("password", "Password", "password", "new-password")}
        {field("address_line", "Street address", "text", "street-address")}
        <label className="grid gap-1.5">
          <span className="font-medium">Suburb</span>
          <select value={form.suburb} onChange={(e) => set("suburb", e.target.value)} aria-invalid={!!errors.suburb}>
            <option value="">Choose your suburb</option>
            {Object.entries(ref.zones).map(([zone, items]) => (
              <optgroup key={zone} label={zone}>
                {items.map((s) => (
                  <option key={s.suburb} value={s.suburb}>
                    {s.suburb} {s.postcode}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          {errors.suburb && <em className="text-sm text-[#b3261e] not-italic">{errors.suburb}</em>}
        </label>
        {field("leave_at", "Where should we leave your dinner?")}
        <fieldset>
          <legend className="mb-2.5 font-semibold">Diet</legend>
          <div className="flex gap-6">
            {[
              ["none", "Everything"],
              ["vegetarian", "Vegetarian"],
            ].map(([value, label]) => (
              <label key={value} className="flex items-center gap-2">
                <input type="radio" name="diet" checked={form.diet === value} onChange={() => set("diet", value as Details["diet"])} /> {label}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-2.5 font-semibold">Allergies</legend>
          <div className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-3">
            {Object.entries(ref.allergens).map(([code, name]) => (
              <label key={code} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.allergens.includes(code)}
                  onChange={(e) =>
                    set("allergens", e.target.checked ? [...form.allergens, code] : form.allergens.filter((a) => a !== code))
                  }
                />{" "}
                {name}
              </label>
            ))}
          </div>
          <p className="mt-1.5 text-sm text-stone">We&apos;ll never send you a dinner containing these.</p>
        </fieldset>
        <button disabled={busy} className={btn("primary", "lg", "w-full")}>
          Start my plan
        </button>
        <p className="text-center text-sm text-stone">No real payment is taken. This is a demo.</p>
      </form>

      <details className={card}>
        <summary className="cursor-pointer font-medium">Not in our delivery area?</summary>
        <form onSubmit={joinWaitlist} className="mt-3 flex flex-wrap items-center gap-3">
          <input
            type="email"
            required
            placeholder="Email"
            aria-label="Email"
            value={wait.email}
            onChange={(e) => setWait({ ...wait, email: e.target.value })}
            className="!w-auto flex-1"
          />
          <input
            inputMode="numeric"
            maxLength={4}
            required
            placeholder="Postcode"
            aria-label="Postcode"
            value={wait.postcode}
            onChange={(e) => setWait({ ...wait, postcode: e.target.value })}
            className="!w-32"
          />
          <button className={btn("outline")}>Join the waitlist</button>
        </form>
      </details>
    </div>
  );
}
