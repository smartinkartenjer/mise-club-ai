"use client";

import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { pathWithoutBase } from "@/lib/base-path";

type Flash = { message: string; kind: "info" | "error"; path: string; id: number };
type FlashApi = { show: (message: string, kind?: "info" | "error", path?: string) => void };

const FlashContext = createContext<FlashApi>({ show: () => {} });
const FlashState = createContext<{ flash: Flash | null; dismiss: () => void }>({ flash: null, dismiss: () => {} });

const SHOW_FOR_MS = { info: 5000, error: 9000 };

/** Short confirmations after an action ("Switched to cook it yourself."). Changes save as soon
 * as they're made, so this toast is the member's only sign it worked: it floats at the bottom of
 * the screen wherever they've scrolled, and fades after a few seconds. */
export function FlashProvider({ children }: { children: React.ReactNode }) {
  const [flash, setFlash] = useState<Flash | null>(null);
  const show = useCallback(
    (message: string, kind: "info" | "error" = "info", path?: string) =>
      setFlash({ message, kind, path: path ?? pathWithoutBase(window.location.pathname), id: Date.now() }),
    [],
  );
  const dismiss = useCallback(() => setFlash(null), []);
  useEffect(() => {
    if (!flash) return;
    const timer = setTimeout(() => setFlash((f) => (f?.id === flash.id ? null : f)), SHOW_FOR_MS[flash.kind]);
    return () => clearTimeout(timer);
  }, [flash]);
  return (
    <FlashContext.Provider value={{ show }}>
      <FlashState.Provider value={{ flash, dismiss }}>{children}</FlashState.Provider>
    </FlashContext.Provider>
  );
}

export function useFlash() {
  return useContext(FlashContext);
}

export function FlashBar() {
  const { flash, dismiss } = useContext(FlashState);
  const pathname = usePathname();
  const visible = flash && flash.path === pathname;
  const tone = flash?.kind === "error" ? "border-tomato bg-tomato-soft" : "border-green bg-leaf";
  return (
    <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex justify-center px-4">
      {visible && (
        <p
          key={flash.id}
          role={flash.kind === "error" ? "alert" : "status"}
          className={`pointer-events-auto flex max-w-[640px] items-start gap-4 rounded-md border-l-[3px] px-4 py-3 shadow-lg ${tone}`}
        >
          <span>
            {flash.kind === "info" && <span aria-hidden className="mr-1.5 font-semibold text-green">✓</span>}
            {flash.message}
          </span>
          <button onClick={dismiss} aria-label="Dismiss" className="-mr-1 cursor-pointer px-1 text-lg leading-none text-stone">
            ×
          </button>
        </p>
      )}
    </div>
  );
}
