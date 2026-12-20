import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/loading";
import { ContactForm } from "./contact-form";

export const metadata: Metadata = { title: "Contact us" };

export default function ContactPage() {
  return (
    <Suspense fallback={<Loading />}>
      <ContactForm />
    </Suspense>
  );
}
