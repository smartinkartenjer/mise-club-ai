"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useSession } from "@/lib/api";
import { btn } from "@/lib/ui";

import { VersionSwitch } from "./version-switch";

function NavLink({ href, active, children }: { href: string; active: boolean; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`border-b-2 py-1.5 text-[1.05rem] no-underline ${
        active ? "border-green font-medium text-green" : "border-transparent text-ink hover:text-green"
      }`}
    >
      {children}
    </Link>
  );
}

export function Header() {
  const pathname = usePathname();
  const { data } = useSession();
  const member = data?.member;
  if (pathname.startsWith("/staff")) {
    // Staff pages have their own bar below; the member nav and log-in buttons don't apply there.
    return (
      <header className="border-b border-line bg-paper">
        <div className="mx-auto flex min-h-[64px] w-full max-w-[1240px] items-center px-4 py-3 sm:px-6">
          <Link href="/" className="font-serif text-[1.7rem] font-semibold tracking-tight text-ink no-underline">
            Mise Club
          </Link>
        </div>
      </header>
    );
  }
  return (
    <header className="border-b border-line bg-paper">
      <div className="mx-auto flex min-h-[76px] w-full max-w-[1240px] flex-wrap items-center gap-x-8 gap-y-3 px-4 py-3 sm:px-6">
        <Link
          href="/"
          className="font-serif text-[1.7rem] font-semibold tracking-tight text-ink no-underline sm:border-r sm:border-line sm:pr-8 sm:text-[1.9rem]"
        >
          Mise Club
        </Link>
        <nav aria-label="Main" className="order-3 flex w-full flex-wrap gap-x-7 sm:order-none sm:w-auto">
          <NavLink href="/menu" active={pathname.startsWith("/menu")}>
            Menu
          </NavLink>
          {member ? (
            <>
              <NavLink href="/dinners" active={pathname.startsWith("/dinners")}>
                My dinners
              </NavLink>
              <NavLink href="/orders" active={pathname.startsWith("/orders")}>
                Orders
              </NavLink>
              <NavLink href="/profile" active={pathname.startsWith("/profile")}>
                My tastes
              </NavLink>
            </>
          ) : (
            <>
              <NavLink href="/#how" active={false}>
                How it works
              </NavLink>
              <NavLink href="/#pricing" active={false}>
                Pricing
              </NavLink>
            </>
          )}
        </nav>
        <div className="ml-auto flex items-center gap-5">
          <VersionSwitch current="v2" loggedIn={!!member} sessionKnown={data !== undefined} />
          {member ? (
            <Link
              href="/account"
              aria-current={pathname.startsWith("/account") ? "page" : undefined}
              className="flex items-center gap-2.5 text-[1.05rem] text-ink no-underline"
            >
              <span>Hi, {member.first_name}</span>
              <span aria-hidden className="grid size-9 place-items-center rounded-full bg-green text-[0.95rem] font-semibold text-paper">
                {member.initial}
              </span>
            </Link>
          ) : data ? (
            <>
              <Link href="/login" className="text-ink no-underline">
                Log in
              </Link>
              <Link href="/signup" className={btn("primary", "sm")}>
                Get started
              </Link>
            </>
          ) : null}
        </div>
      </div>
    </header>
  );
}
