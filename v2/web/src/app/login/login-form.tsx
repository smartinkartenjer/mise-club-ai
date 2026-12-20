"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { apiSend, refreshAll } from "@/lib/api";
import { btn, card } from "@/lib/ui";

export function LoginForm() {
  const params = useSearchParams();
  const router = useRouter();
  const flash = useFlash();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const next = params.get("next") ?? "/menu";
  const safeNext = next.startsWith("/") && !next.startsWith("//") ? next : "/menu";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiSend("/api/login", { email, password });
      await refreshAll();
      router.push(safeNext);
    } catch (err) {
      flash.show((err as Error).message, "error");
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[720px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Log in</h1>
      <form onSubmit={submit} className={`${card} my-6 grid gap-5`}>
        <label className="grid gap-1.5">
          <span className="font-medium">Email</span>
          <input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="grid gap-1.5">
          <span className="font-medium">Password</span>
          <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <button disabled={busy} className={btn("primary", "md", "w-full")}>
          Log in
        </button>
      </form>
      <p className="text-sm text-stone">
        Demo login: <code className="rounded bg-leaf px-1.5">sam.taylor@example.com</code> /{" "}
        <code className="rounded bg-leaf px-1.5">mise-demo</code> (every sample member uses the same password).
      </p>
      <p className="mt-2 text-stone">
        New here? <Link href="/signup">Start your plan</Link>
      </p>
    </div>
  );
}
