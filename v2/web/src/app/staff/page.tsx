"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import useSWR from "swr";

import { Loading } from "@/components/loading";
import { apiGet } from "@/lib/api";
import type { StaffSession } from "@/lib/types";

const HOME: Record<string, string> = { ceo: "/staff/ceo", chef: "/staff/kitchen", ops: "/staff/kitchen", care: "/staff/inbox", marketing: "/staff/at-risk" };

export default function StaffHome() {
  const router = useRouter();
  const { data } = useSWR<StaffSession>("/api/staff/session", apiGet);
  useEffect(() => {
    if (data) router.replace(data.staff ? HOME[data.staff.role] ?? "/staff/ceo" : "/staff/login");
  }, [data, router]);
  return <Loading />;
}
