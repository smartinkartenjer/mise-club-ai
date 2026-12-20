"use client";

import Link from "next/link";
import { useRef, useState } from "react";

import { useFlash } from "@/components/flash";
import { Loading } from "@/components/loading";
import { apiSend, refreshAll, useApi, useReference, useSession } from "@/lib/api";
import { longDate, sydneyDate } from "@/lib/format";
import type { ProfilePayload } from "@/lib/types";
import { btn, card } from "@/lib/ui";

const SPICE = ["None", "Mild", "Medium", "Hot"];

export default function ProfilePage() {
  const { data, mutate } = useApi<ProfilePayload>("/api/profile");
  if (!data) return <Loading />;
  return <ProfileView key={JSON.stringify(data.profile)} data={data} onSaved={(d) => mutate(d, { revalidate: false })} />;
}

function ProfileView({ data, onSaved }: { data: ProfilePayload; onSaved: (d: ProfilePayload) => void }) {
  const { data: session } = useSession();
  const { data: ref } = useReference();
  const flash = useFlash();
  const p = data.profile;
  const [likes, setLikes] = useState<string[]>(p?.likes ?? []);
  const [dislikes, setDislikes] = useState<string[]>(p?.dislikes ?? []);
  const [spice, setSpice] = useState(p?.spice_max ?? 2);
  const [cook, setCook] = useState<string>(p?.max_cook_minutes ? String(p.max_cook_minutes) : "");
  const [household, setHousehold] = useState(p?.household ?? "");
  const [notes, setNotes] = useState<string[]>(p?.notes ?? []);
  const [busy, setBusy] = useState(false);
  const forgetDialog = useRef<HTMLDialogElement>(null);
  const member = session?.member;

  async function run(path: string, body?: unknown, method = "PUT") {
    setBusy(true);
    try {
      const res = await apiSend<ProfilePayload>(path, body, method);
      if (res.message) flash.show(res.message);
      onSaved(res);
      refreshAll();
    } catch (err) {
      flash.show((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[760px] px-4 pt-10 pb-18 sm:px-6">
      <p className="eyebrow mb-2 text-green">My tastes</p>
      <h1 className="text-[clamp(2rem,4vw,3.25rem)]">What we know about you</h1>
      <p className="mt-2 text-stone">
        This is everything the dinner helper uses to pick dinners for you. It&apos;s yours: change anything, or delete it. Allergies and
        diet live on <Link href="/account">your account</Link> and are always enforced, whatever the helper says.
      </p>

      {member && ref && (
        <section className={`${card} my-6`}>
          <h2 className="mb-3 text-2xl">Always applied</h2>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
            <dt className="font-semibold">Allergies</dt>
            <dd>{member.allergens.length ? member.allergens.map((a) => ref.allergens[a]).join(", ") : "None"}</dd>
            <dt className="font-semibold">Diet</dt>
            <dd>{member.diet === "vegetarian" ? "Vegetarian" : "Everything"}</dd>
          </dl>
          <p className="mt-3 text-sm text-stone">
            The helper can never choose a dinner with these allergens; the system blocks it. <Link href="/account">Change on your account</Link>
          </p>
        </section>
      )}

      <form
        className={`${card} my-6 grid gap-5`}
        onSubmit={(e) => {
          e.preventDefault();
          run("/api/profile", { likes, dislikes, spice_max: spice, max_cook_minutes: cook ? Number(cook) : null, household, notes });
        }}
      >
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-2xl">Your taste profile</h2>
          {p && (
            <p className="text-sm text-stone">
              Last updated {longDate(sydneyDate(p.updated_at))} {p.updated_by === "chat" ? "by the helper" : p.updated_by === "member" ? "by you" : ""}
            </p>
          )}
        </div>
        {!p && <p className="text-stone">Nothing saved yet. Open the chat (bottom right) and the helper will ask a few quick questions.</p>}
        <ChipList label="Dinners and cuisines you love" items={likes} onChange={setLikes} placeholder="e.g. Japanese" />
        <ChipList label="Things you don't like" items={dislikes} onChange={setDislikes} placeholder="e.g. coriander" />
        <label className="grid gap-1.5">
          <span className="font-medium">How spicy?</span>
          <select value={spice} onChange={(e) => setSpice(Number(e.target.value))}>
            {SPICE.map((s, i) => (
              <option key={s} value={i}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1.5">
          <span className="font-medium">Longest you&apos;re happy to cook on a weeknight (minutes)</span>
          <input type="number" min={10} max={90} value={cook} onChange={(e) => setCook(e.target.value)} placeholder="Any" />
        </label>
        <label className="grid gap-1.5">
          <span className="font-medium">Who&apos;s eating</span>
          <input type="text" maxLength={200} value={household} onChange={(e) => setHousehold(e.target.value)} placeholder="e.g. two adults and a fussy 8-year-old" />
        </label>
        <div>
          <p className="mb-1.5 font-medium">Other things you&apos;ve told the helper</p>
          {notes.length === 0 && <p className="text-sm text-stone">Nothing yet.</p>}
          <ul className="space-y-1.5">
            {notes.map((n, i) => (
              <li key={i} className="flex items-start justify-between gap-3 rounded-md border border-line px-3 py-2 text-sm">
                {n}
                <button type="button" onClick={() => setNotes(notes.filter((_, j) => j !== i))} aria-label="Delete this note" className="cursor-pointer text-stone">
                  ×
                </button>
              </li>
            ))}
          </ul>
        </div>
        <button disabled={busy} className={btn("primary")}>
          Save
        </button>
      </form>

      <section className={`${card} my-6`}>
        <h2 className="mb-2 text-2xl">What the helper remembers from your chats</h2>
        <p className="mb-4 text-stone">
          After each chat the helper saves a short summary, and keeps the chat searchable ({data.searchable_chunks} pieces) so it can
          find &quot;that curry we talked about&quot;. Chats stay within Mise Club.
        </p>
        {data.chat_summaries.length === 0 ? (
          <p className="text-sm text-stone">No past chats saved.</p>
        ) : (
          <ul className="mb-4 border-t border-line">
            {data.chat_summaries.map((c) => (
              <li key={c.id} className="border-b border-line py-2.5 text-sm">
                <span className="text-stone">{longDate(sydneyDate(c.date))}: </span>
                {c.summary}
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap gap-3">
          <button disabled={busy} onClick={() => forgetDialog.current?.showModal()} className={btn("outline")}>
            Forget my past chats
          </button>
          <button disabled={busy || !p} onClick={() => run("/api/profile", undefined, "DELETE")} className={btn("ghost")}>
            Clear my taste profile
          </button>
        </div>
        <dialog ref={forgetDialog} aria-labelledby="forget-title" className="m-auto w-[calc(100%-32px)] max-w-[480px] rounded-[10px] bg-paper p-8 text-center shadow-2xl">
          <h2 id="forget-title" className="mb-3 text-2xl">
            Forget your past chats?
          </h2>
          <p>The helper will no longer see summaries of, or search, your earlier chats. Your dinners and ratings aren&apos;t affected.</p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <button onClick={() => forgetDialog.current?.close()} className={btn("outline")}>
              Keep them
            </button>
            <button
              onClick={() => {
                forgetDialog.current?.close();
                run("/api/profile/chats", undefined, "DELETE");
              }}
              className={btn("primary")}
            >
              Forget them
            </button>
          </div>
        </dialog>
      </section>
    </div>
  );
}

function ChipList({ label, items, onChange, placeholder }: { label: string; items: string[]; onChange: (v: string[]) => void; placeholder: string }) {
  const [text, setText] = useState("");
  const add = () => {
    const t = text.trim();
    if (t && !items.includes(t)) onChange([...items, t]);
    setText("");
  };
  return (
    <div>
      <p className="mb-1.5 font-medium">{label}</p>
      <div className="mb-2 flex flex-wrap gap-2">
        {items.map((it) => (
          <span key={it} className="inline-flex items-center gap-1.5 rounded-full bg-leaf px-3 py-1 text-sm text-green-dark">
            {it}
            <button type="button" onClick={() => onChange(items.filter((x) => x !== it))} aria-label={`Remove ${it}`} className="cursor-pointer">
              ×
            </button>
          </span>
        ))}
        {items.length === 0 && <span className="text-sm text-stone">None</span>}
      </div>
      <div className="flex gap-2">
        <input
          type="text"
          value={text}
          maxLength={40}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add();
            }
          }}
          placeholder={placeholder}
          aria-label={`Add to: ${label}`}
        />
        <button type="button" onClick={add} className={btn("ghost", "sm", "shrink-0")}>
          Add
        </button>
      </div>
    </div>
  );
}
