"use client";

import { money } from "@/lib/format";
import type { Format } from "@/lib/types";

const LABELS: Record<Format, string> = { heat: "Ready to heat", kit: "Cook it yourself" };

/** Two-option switch between ready to heat and cook it yourself, with each option's price. */
export function FormatToggle({
  value,
  prices,
  disabled,
  onChange,
  size = "md",
}: {
  value: Format;
  prices?: Record<Format, number> | null;
  disabled?: boolean;
  onChange: (f: Format) => void;
  size?: "sm" | "md";
}) {
  return (
    <div role="radiogroup" aria-label="Format" className="grid grid-cols-2 gap-1 rounded-md border border-line-strong bg-paper p-1">
      {(["heat", "kit"] as const).map((f) => {
        const on = value === f;
        return (
          <button
            key={f}
            type="button"
            role="radio"
            aria-checked={on}
            disabled={disabled}
            onClick={() => !on && onChange(f)}
            className={`cursor-pointer rounded px-2 text-center leading-tight transition-colors disabled:cursor-not-allowed ${
              size === "sm" ? "py-1.5 text-[0.8rem]" : "py-2 text-sm"
            } ${on ? "bg-green text-paper" : "text-ink hover:bg-surface"}`}
          >
            <span className="block font-medium">{LABELS[f]}</span>
            {prices && <span className={`block text-[0.75rem] ${on ? "text-paper/80" : "text-stone"}`}>{money(prices[f])}</span>}
          </button>
        );
      })}
    </div>
  );
}
