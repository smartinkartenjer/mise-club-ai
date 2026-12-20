import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/loading";
import { MenuView } from "./menu-view";

export const metadata: Metadata = { title: "Dinner menu" };

export default function MenuPage() {
  return (
    <Suspense fallback={<Loading />}>
      <MenuView />
    </Suspense>
  );
}
