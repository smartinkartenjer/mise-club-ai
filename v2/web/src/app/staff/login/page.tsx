"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { apiSend, refreshAll } from "@/lib/api";
import { btn, card } from "@/lib/ui";

const PEOPLE = [
  ["nadia", "Nadia, CEO"], ["tom", "Tom, head chef"], ["ben", "Ben, ops lead"],
  ["priya", "Priya, customer care"], ["ana", "Ana, marketing"],
];

export default function StaffLogin() {
  const router = useRouter();
  const flash = useFlash();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function login(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiSend("/api/staff/login", { email, password });
      await refreshAll();
      router.push("/staff");
    } catch (err) {
      flash.show((err as Error).message, "error");
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[720px] px-4 pt-10 pb-18 sm:px-6">
      <p className="eyebrow mb-2 text-green">Mise Club team</p>
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Staff log in</h1>
      <form onSubmit={login} className={`${card} my-6 grid gap-5`}>
        <label className="grid gap-1.5">
          <span className="font-medium">Email</span>
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="grid gap-1.5">
          <span className="font-medium">Password</span>
          <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <button disabled={busy} className={btn("primary", "md", "w-full")}>
          Log in
        </button>
      </form>
      <p className="mb-2 text-sm text-stone">Demo staff (password <code className="rounded bg-leaf px-1.5">mise-demo</code>):</p>
      <div className="flex flex-wrap gap-2">
        {PEOPLE.map(([slug, label]) => (
          <button
            key={slug}
            type="button"
            onClick={() => {
              setEmail(`${slug}@staff.example.com`);
              setPassword("mise-demo");
            }}
            className="cursor-pointer rounded-full border border-line-strong bg-surface px-3 py-1.5 text-sm"
          >
            {label}
          </button>
        ))}
      </div>
    </div>
  );
}
