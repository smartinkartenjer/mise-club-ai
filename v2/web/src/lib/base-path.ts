/**
 * Where the site lives under its domain: "" locally, "/mise-club" on martinrajs.com.
 * Set at build time with MISE_BASE_PATH (see next.config.ts). Next.js adds it to page links and
 * router calls itself; plain fetches and image sources need it added by hand, through these.
 */
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

/** "/api/menu" -> "/mise-club/api/menu" when deployed under a path. */
export function withBase(path: string) {
  return path.startsWith("/") ? BASE_PATH + path : path;
}

/** The current page's path without the base path, as usePathname() reports it. */
export function pathWithoutBase(path: string) {
  return BASE_PATH && path.startsWith(BASE_PATH) ? path.slice(BASE_PATH.length) || "/" : path;
}
