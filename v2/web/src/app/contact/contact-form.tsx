"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { apiSend, useReference, useSession } from "@/lib/api";
import { btn, card } from "@/lib/ui";

export function ContactForm() {
  const params = useSearchParams();
  const { data: ref } = useReference();
  const { data: session } = useSession();
  const flash = useFlash();
  const [topic, setTopic] = useState(params.get("topic") ?? "delivery");
  const [message, setMessage] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiSend<{ message: string }>("/api/contact", { topic, message, name, email });
      setSent(res.message);
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  if (!ref || !session) return <Loading />;

  return (
    <div className="mx-auto w-full max-w-[720px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">Contact us</h1>
      {sent ? (
        <>
          <p className="my-4 rounded-md border border-line bg-surface p-4">{sent}</p>
          <Link href="/" className="font-semibold">
            Back to home <span aria-hidden>→</span>
          </Link>
        </>
      ) : (
        <>
          <p className="text-stone">
            We reply within 1 business day, Mon–Fri 9am–5pm. For anything urgent on delivery day, call 02 9000 0000.
          </p>
          <form onSubmit={submit} className={`${card} my-6 grid gap-5`}>
            {!session.member && (
              <>
                <label className="grid gap-1.5">
                  <span className="font-medium">Name</span>
                  <input required value={name} onChange={(e) => setName(e.target.value)} />
                </label>
                <label className="grid gap-1.5">
                  <span className="font-medium">Email</span>
                  <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
                </label>
              </>
            )}
            <label className="grid gap-1.5">
              <span className="font-medium">What&apos;s it about?</span>
              <select value={topic} onChange={(e) => setTopic(e.target.value)}>
                {Object.entries(ref.contact_topics).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="grid gap-1.5">
              <span className="font-medium">Message</span>
              <textarea rows={5} required value={message} onChange={(e) => setMessage(e.target.value)} />
            </label>
            <button disabled={busy} className={btn("primary")}>
              Send message
            </button>
          </form>
        </>
      )}
    </div>
  );
}
