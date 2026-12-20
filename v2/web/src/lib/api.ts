"use client";

import useSWR, { mutate } from "swr";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { withBase } from "./base-path";
import type { Reference, Session } from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public errors: Record<string, string> = {},
  ) {
    super(message);
  }
}

async function handle<T>(res: Response): Promise<T> {
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body.detail === "string" ? body.detail : "Something went wrong. Please try again.";
    throw new ApiError(res.status, detail, body.errors ?? {});
  }
  return body as T;
}

export function apiGet<T>(path: string): Promise<T> {
  return fetch(withBase(path), { credentials: "same-origin", cache: "no-store" }).then((r) => handle<T>(r));
}

export async function apiSend<T>(path: string, body?: unknown, method = "POST"): Promise<T> {
  const res = await fetch(withBase(path), {
    method,
    credentials: "same-origin",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return handle<T>(res);
}

/** Re-fetch everything on screen, e.g. after a change or a demo-clock move. */
export function refreshAll() {
  return mutate(() => true);
}

/** Load data for a page. Sends the visitor to the login page if the API answers 401 and the
 * session confirms nobody is logged in. (Next 16 keeps visited pages alive in the background,
 * so a page can still hold a 401 from before the member logged in; the session is the truth.) */
export function useApi<T>(path: string | null) {
  const router = useRouter();
  const pathname = usePathname();
  const swr = useSWR<T, ApiError>(path, apiGet, { revalidateOnFocus: false });
  const { data: session } = useSession();
  const loggedOut = session !== undefined && session.member === null;
  const unauthorised = swr.error?.status === 401 && loggedOut;
  useEffect(() => {
    if (unauthorised) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [unauthorised, router, pathname]);
  const stale401 = swr.error?.status === 401 && !!session?.member;
  const { mutate: refetch } = swr;
  useEffect(() => {
    // Logged in now, but this page still holds an old 401: fetch again.
    if (stale401) refetch();
  }, [stale401, refetch]);
  return swr;
}

export function useSession() {
  return useSWR<Session, ApiError>("/api/session", apiGet, { revalidateOnFocus: false });
}

export function useReference() {
  return useSWR<Reference, ApiError>("/api/reference", apiGet, {
    revalidateOnFocus: false,
    revalidateIfStale: false,
  });
}

/** Staff pages: like useApi, but a 401 sends the visitor to the staff login. */
export function useStaffApi<T>(path: string | null) {
  const router = useRouter();
  const swr = useSWR<T, ApiError>(path, apiGet, { revalidateOnFocus: false });
  const { data: session } = useSWR<{ staff: unknown }, ApiError>("/api/staff/session", apiGet, { revalidateOnFocus: false });
  const loggedOut = session !== undefined && session.staff === null;
  const unauthorised = swr.error?.status === 401 && loggedOut;
  useEffect(() => {
    if (unauthorised) router.replace("/staff/login");
  }, [unauthorised, router]);
  return swr;
}
