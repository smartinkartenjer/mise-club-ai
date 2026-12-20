import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/loading";
import { OrderView } from "./order-view";

export const metadata: Metadata = { title: "Order status" };

export default function OrderPage() {
  return (
    <Suspense fallback={<Loading />}>
      <OrderView />
    </Suspense>
  );
}
