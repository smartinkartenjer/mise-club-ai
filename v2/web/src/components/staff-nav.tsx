"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import useSWR from "swr";

import { apiGet, apiSend, refreshAll } from "@/lib/api";
import type { StaffSession } from "@/lib/types";

const LINKS = [
  { href: "/staff/ceo", label: "CEO page" },
  { href: "/staff/kitchen", label: "Kitchen" },
  { href: "/staff/inbox", label: "Care inbox" },
  { href: "/staff/at-risk", label: "At-risk members" },
  { href: "/staff/evals", label: "Evals & reviews" },
];

/** The staff screens' bar: who's logged in, and the five staff pages. */
export function StaffNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { data } = useSWR<StaffSession>("/api/staff/session", apiGet, { revalidateOnFocus: false });
  if (pathname === "/staff/login" || !data?.staff) return null;
  return (
    <div className="border-b border-line bg-ink text-paper">
      <div className="mx-auto flex w-full max-w-[1240px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5 text-sm sm:px-6">
        <span className="eyebrow text-paper/70">Staff · {data.staff.name}</span>
        <nav aria-label="Staff" className="flex flex-wrap gap-x-5 gap-y-1">
          {LINKS.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              aria-current={pathname.startsWith(l.href) ? "page" : undefined}
              className={`no-underline ${pathname.startsWith(l.href) ? "font-semibold text-paper underline underline-offset-4" : "text-paper/80 hover:text-paper"}`}
            >
              {l.label}
              {l.href === "/staff/inbox" && data.open_handoffs > 0 && (
                <span className="ml-1.5 rounded-full bg-tomato px-1.5 py-0.5 text-[0.7rem] font-semibold text-white">{data.open_handoffs}</span>
              )}
            </Link>
          ))}
        </nav>
        <span className="ml-auto flex items-center gap-4">
          {!data.ai_enabled && <span className="rounded bg-tomato px-2 py-0.5 text-xs font-semibold text-white">AI off: no valid key</span>}
          <button
            onClick={async () => {
              await apiSend("/api/staff/logout");
              await refreshAll();
              router.push("/staff/login");
            }}
            className="cursor-pointer text-paper/80 underline"
          >
            Log out
          </button>
        </span>
      </div>
    </div>
  );
}
