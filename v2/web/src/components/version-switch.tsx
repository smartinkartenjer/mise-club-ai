"use client";

import { useEffect } from "react";

/**
 * "Old version / New version" switch in the header.
 *
 * One address serves both versions: the proxy (deploy/Caddyfile) reads the `mise_version` cookie
 * and sends each request to v1 or v2, so URLs stay the same. In local development the versions run
 * on different ports, so the switch jumps between :3000 and :3001 instead.
 *
 * A visitor logged in as the demo member stays logged in: the switch adds `?demo=sam`, and the other
 * version logs in as Sam on arrival. This file is the single source: v1's deploy build copies it in
 * (deploy/web.Dockerfile), so v1's own code stays exactly as it was before AI. It reads the base path
 * (e.g. "/mise-club") from the build directly, because v1 has no shared helper for it.
 */

type Version = "v1" | "v2";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const DEMO = { email: "sam.taylor@example.com", password: "mise-demo" };
// Pages v1 has; anywhere else (e.g. v2's "My tastes") switches to v1's home page.
const V1_PAGES = ["/menu", "/dinners", "/orders", "/account", "/login", "/signup", "/contact"];
const DEV_PORTS: Record<string, string> = { "3000": "3001", "3001": "3000" };

function pathIn(target: Version, path: string) {
  if (target === "v2" || path === "/") return path;
  return V1_PAGES.some((p) => path === p || path.startsWith(p + "/")) ? path : "/";
}

function switchTo(target: Version, loggedIn: boolean) {
  const here = window.location.pathname;
  const path = BASE + pathIn(target, BASE && here.startsWith(BASE) ? here.slice(BASE.length) || "/" : here);
  const query = loggedIn ? "?demo=sam" : "";
  const otherPort = DEV_PORTS[window.location.port];
  if (otherPort) {
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- another app on another port
    window.location.assign(`${window.location.protocol}//${window.location.hostname}:${otherPort}${path}${query}`);
    return;
  }
  const secure = window.location.protocol === "https:" ? "; secure" : "";
  document.cookie = `mise_version=${target}; path=${BASE || "/"}; max-age=${60 * 60 * 24 * 30}; samesite=lax${secure}`;
  // A full page load on purpose: the other version is a different app behind the same address.
  window.location.assign(path + query);
}

/** Arriving with ?demo=sam and not logged in: log in as the demo member, then drop the parameter. */
function useDemoArrival(sessionKnown: boolean, loggedIn: boolean) {
  useEffect(() => {
    const url = new URL(window.location.href);
    if (!sessionKnown || url.searchParams.get("demo") !== "sam") return;
    url.searchParams.delete("demo");
    const clean = url.pathname + url.search + url.hash;
    if (loggedIn) {
      window.history.replaceState(null, "", clean);
      return;
    }
    fetch(`${BASE}/api/login`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(DEMO) })
      .finally(() => window.location.replace(clean));
  }, [sessionKnown, loggedIn]);
}

export function VersionSwitch({ current, loggedIn, sessionKnown }: { current: Version; loggedIn: boolean; sessionKnown: boolean }) {
  useDemoArrival(sessionKnown, loggedIn);
  const options: [Version, string, string][] = [
    ["v1", "Old version", "Old"],
    ["v2", "New version", "New"],
  ];
  return (
    <div role="group" aria-label="Site version" className="flex rounded-full border border-line-strong bg-surface p-0.5 text-sm">
      {options.map(([v, label, short]) => {
        const active = v === current;
        return (
          <button
            key={v}
            type="button"
            aria-pressed={active}
            onClick={() => !active && switchTo(v, loggedIn)}
            title={v === "v1" ? "The site before AI" : "The same site with AI"}
            aria-label={label}
            className={`cursor-pointer rounded-full px-2.5 py-1.5 whitespace-nowrap sm:px-3 ${
              active ? "bg-green font-medium text-paper" : "text-ink hover:text-green"
            }`}
          >
            <span className="sm:hidden">{short}</span>
            <span className="hidden sm:inline">{label}</span>
          </button>
        );
      })}
    </div>
  );
}
