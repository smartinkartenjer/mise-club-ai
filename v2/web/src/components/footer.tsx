"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { apiSend, refreshAll, useSession } from "@/lib/api";
import { clockLabel, clockValue } from "@/lib/format";
import { btn } from "@/lib/ui";
import { useFlash } from "./flash";
import { OPEN_INTRO_EVENT } from "@/components/intro-gate";

export function Footer() {
  const { data } = useSession();
  const router = useRouter();
  const flash = useFlash();

  async function logout() {
    await apiSend("/api/logout");
    await refreshAll();
    router.push("/");
  }

  return (
    <footer className="mt-6 border-t border-line">
      <div className="mx-auto flex w-full max-w-[1240px] flex-wrap justify-between gap-8 px-4 py-8 sm:px-6">
        <div>
          <p className="mb-1 font-serif text-[1.4rem] font-semibold">Mise Club</p>
          <p className="text-sm text-stone">
            Dinners from our Sydney kitchen, delivered every day, 4–7pm.
            <br />
            Prepared in a kitchen that handles all major allergens.
            <br />
            Meal photos are AI-generated illustrations.
          </p>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap items-start gap-6">
          <Link href="/menu" className="text-ink">Dinner menu</Link>
          <Link href="/#how" className="text-ink">How it works</Link>
          <Link href="/contact" className="text-ink">Contact us</Link>
          <Link href="/staff" className="text-ink">Staff</Link>
          <button
            type="button"
            onClick={() => window.dispatchEvent(new Event(OPEN_INTRO_EVENT))}
            className="cursor-pointer text-ink underline-offset-4 hover:underline"
          >
            Watch the 90-second intro
          </button>
          {data?.member && (
            <button onClick={logout} className="cursor-pointer text-green underline underline-offset-4">
              Log out
            </button>
          )}
        </nav>
      </div>
      {data && <DemoClock now={data.now} presets={data.clock_presets} onError={(m) => flash.show(m, "error")} />}
    </footer>
  );
}

function DemoClock({
  now,
  presets,
  onError,
}: {
  now: string;
  presets: { value: string; label: string }[];
  onError: (message: string) => void;
}) {
  const current = clockValue(now);
  const [when, setWhen] = useState(current);
  const [busy, setBusy] = useState(false);

  async function move(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiSend("/api/demo/clock", { when });
      await refreshAll();
    } catch (err) {
      onError((err as Error).message);
      setWhen(current);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="bg-ink text-sm text-paper">
      <div className="mx-auto flex w-full max-w-[1240px] flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <p>
          <strong>Demo clock:</strong> {clockLabel(now)}. Mise Club v2 (with AI) is a made-up business for a demo.
        </p>
        <form onSubmit={move} className="flex w-full min-w-0 gap-2 sm:w-auto">
          <label htmlFor="clock" className="sr-only">
            Move the demo clock to
          </label>
          <select
            id="clock"
            value={presets.some((p) => p.value === when) ? when : ""}
            onChange={(e) => setWhen(e.target.value)}
            className="min-w-0 flex-1 !border-[#555] !bg-ink !px-2.5 !py-1.5 !text-paper sm:!w-auto sm:flex-none"
          >
            {!presets.some((p) => p.value === when) && <option value="">Choose a time</option>}
            {presets.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          <button disabled={busy} className={btn("ghost", "sm", "!border-[#777] !text-paper hover:!bg-[#2a2a2a]")}>
            Move clock
          </button>
        </form>
      </div>
    </div>
  );
}
