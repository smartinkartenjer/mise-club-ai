"use client";

import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { withBase } from "@/lib/base-path";

/**
 * The 90-second intro video that opens the site.
 *
 * - First visit in a browser: it must be watched to the end before the site opens. A click on Play is
 *   needed anyway (browsers block sound until the visitor interacts), and skipping ahead is undone.
 * - When it ends, localStorage `mise_intro_watched` is set. Later visits show it once per browser
 *   session (sessionStorage) with a Skip button from the start.
 * - The footer's "Watch the 90-second intro" link reopens it (window event `mise:open-intro`).
 * - Never on staff pages. Until the video file exists the gate stays out of the way entirely.
 *
 * The flag lives in this browser only: a private window or another device counts as a first visit.
 */

const VIDEO = withBase("/intro/mise-club-intro.mp4");
const POSTER = withBase("/intro/poster.jpg");
const WATCHED = "mise_intro_watched";
const SEEN_THIS_SESSION = "mise_intro_seen_session";
export const OPEN_INTRO_EVENT = "mise:open-intro";

function read(store: () => Storage, key: string) {
  try {
    return store().getItem(key);
  } catch {
    return null;
  }
}
function write(store: () => Storage, key: string, value: string) {
  try {
    store().setItem(key, value);
  } catch {
    /* storage blocked: the gate simply shows again next time */
  }
}
const local = () => window.localStorage;
const session = () => window.sessionStorage;

export function IntroGate() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [canSkip, setCanSkip] = useState(false);

  // Decide once on arrival whether to show the intro (only if the video file exists).
  useEffect(() => {
    if (pathname.startsWith("/staff")) return;
    const watched = read(local, WATCHED) === "1";
    if (watched && read(session, SEEN_THIS_SESSION) === "1") return;
    let cancelled = false;
    fetch(VIDEO, { method: "HEAD" })
      .then((r) => {
        if (cancelled || !r.ok) return;
        write(session, SEEN_THIS_SESSION, "1");
        setCanSkip(watched);
        setOpen(true);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
    // Only on first load: moving between pages must not reopen it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const reopen = () => {
      setCanSkip(read(local, WATCHED) === "1");
      setOpen(true);
    };
    window.addEventListener(OPEN_INTRO_EVENT, reopen);
    return () => window.removeEventListener(OPEN_INTRO_EVENT, reopen);
  }, []);

  if (!open) return null;
  return <IntroDialog canSkip={canSkip} onDone={() => setOpen(false)} />;
}

function IntroDialog({ canSkip, onDone }: { canSkip: boolean; onDone: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const furthest = useRef(0);
  const [started, setStarted] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [failed, setFailed] = useState(false);
  const skippable = canSkip || failed;

  useEffect(() => {
    const d = dialog.current;
    if (d && !d.open) d.showModal();
    const before = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = before;
    };
  }, []);

  const finish = useCallback(() => {
    write(local, WATCHED, "1");
    dialog.current?.close();
    onDone();
  }, [onDone]);

  const play = () => {
    const v = video.current;
    if (!v) return;
    setStarted(true);
    v.play().catch(() => setFailed(true));
  };

  return (
    <dialog
      ref={dialog}
      aria-labelledby="intro-title"
      onCancel={(e) => {
        // Esc closes only when skipping is allowed.
        if (!skippable) e.preventDefault();
        else finish();
      }}
      className="m-0 h-full max-h-none w-full max-w-none bg-[#0f0f0e]/95 p-0 text-paper backdrop:bg-black/70"
    >
      <div className="mx-auto flex h-full w-full max-w-[1280px] flex-col justify-center gap-4 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow text-[#9fd3b8]">Before you look around</p>
            <h2 id="intro-title" className="text-[clamp(1.4rem,3vw,2.2rem)] text-paper">
              A 90-second intro from Martin
            </h2>
          </div>
          {skippable && (
            <button
              type="button"
              onClick={finish}
              className="cursor-pointer rounded-full border border-[#555] px-4 py-2 text-sm text-paper hover:bg-white/10"
            >
              Skip intro
            </button>
          )}
        </div>

        <div className="relative overflow-hidden rounded-xl bg-black shadow-2xl">
          <video
            ref={video}
            src={VIDEO}
            poster={POSTER}
            playsInline
            preload="metadata"
            className="aspect-video w-full"
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onError={() => setFailed(true)}
            onEnded={finish}
            onTimeUpdate={(e) => {
              const v = e.currentTarget;
              furthest.current = Math.max(furthest.current, v.currentTime);
              if (v.duration) setProgress(v.currentTime / v.duration);
            }}
            onSeeking={(e) => {
              // First time through, jumping ahead is undone.
              const v = e.currentTarget;
              if (!skippable && v.currentTime > furthest.current + 0.5) v.currentTime = furthest.current;
            }}
            onClick={() => started && video.current && (playing ? video.current.pause() : video.current.play())}
          />
          {!started && (
            <button
              type="button"
              onClick={play}
              className="absolute inset-0 flex cursor-pointer items-end justify-center bg-gradient-to-t from-black/45 via-transparent to-transparent pb-[6%] text-paper"
            >
              <span className="flex items-center gap-3 rounded-full bg-green px-7 py-4 text-lg font-medium shadow-lg">
                <span aria-hidden className="text-xl">▶</span> Play the intro · 90 s · sound on
              </span>
            </button>
          )}
        </div>

        <div className="flex items-center gap-3 text-sm text-[#b9b5ab]">
          {started && (
            <button
              type="button"
              onClick={() => video.current && (playing ? video.current.pause() : video.current.play())}
              className="cursor-pointer rounded-full border border-[#555] px-3 py-1.5 text-paper hover:bg-white/10"
            >
              {playing ? "Pause" : "Resume"}
            </button>
          )}
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/15" aria-hidden>
            <div className="h-full bg-[#9fd3b8]" style={{ width: `${progress * 100}%` }} />
          </div>
          <span>{skippable ? "Skip any time" : "The site opens when the intro ends"}</span>
        </div>
      </div>
    </dialog>
  );
}
