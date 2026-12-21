import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import { Suspense } from "react";

import { ChatProvider } from "@/components/chat/chat-provider";
import { FlashBar, FlashProvider } from "@/components/flash";
import { Footer } from "@/components/footer";
import { Header } from "@/components/header";
import { IntroGate } from "@/components/intro-gate";
import "./globals.css";

const fraunces = Fraunces({ variable: "--font-fraunces", subsets: ["latin"], weight: ["500", "600"] });
const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "Mise Club", template: "%s · Mise Club" },
  description: "Dinners from a Sydney kitchen, delivered on the nights you choose. A demo business.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-AU" className={`${fraunces.variable} ${inter.variable}`}>
      <body className="flex min-h-screen flex-col">
        <a
          href="#main"
          className="absolute -left-[999px] z-10 bg-surface px-3 py-2 focus:top-2 focus:left-4"
        >
          Skip to content
        </a>
        <Suspense fallback={<div className="min-h-[76px] border-b border-line" />}>
          <FlashProvider>
            <ChatProvider>
              <Header />
              <FlashBar />
              <main id="main" className="flex-1">
                {children}
              </main>
              <Footer />
              <IntroGate />
            </ChatProvider>
          </FlashProvider>
        </Suspense>
      </body>
    </html>
  );
}
