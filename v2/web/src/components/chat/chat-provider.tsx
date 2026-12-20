"use client";

import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useRef, useState } from "react";
import { mutate, useSWRConfig } from "swr";

import { apiSend, useSession } from "@/lib/api";
import type { ChatPayload } from "@/lib/types";

import { ChatLightbox } from "./chat-lightbox";
import { hasMemberMessage, hasPendingProposal } from "./messages";

const CHAT = "/api/chat";

type ChatApi = {
  /** Open the helper; with `prefill`, send that as the member's first message. */
  openChat: (prefill?: string) => void;
};

const ChatContext = createContext<ChatApi>({ openChat: () => {} });

export function useChat() {
  return useContext(ChatContext);
}

/** Re-fetch what the page behind shows (dinners, orders…), but not the chat itself. */
function refreshPage() {
  return mutate((key) => key !== CHAT);
}

/** The member chat helper, available on every page: a floating "Ask Mise" button and a lightbox.
 * The send logic lives here, not in the lightbox, so a page can open the chat and send a first
 * message in one click (`openChat("Skip Friday")`). */
export function ChatProvider({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { data: session } = useSession();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [pendingText, setPendingText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const { cache } = useSWRConfig();

  const call = useCallback(async (path: string, body?: unknown, opts: { refresh?: boolean } = {}) => {
    setBusy(true);
    setError(null);
    try {
      const res = await apiSend<ChatPayload>(path, body);
      await mutate(CHAT, res, { revalidate: false });
      if (opts.refresh !== false) refreshPage(); // changes made through the chat show up on the page behind it
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
      setPendingText(null);
    }
  }, []);

  const send = useCallback(
    (message: string) => {
      const t = message.trim();
      if (!t) return;
      setPendingText(t);
      void call("/api/chat/message", { text: t });
    },
    [call],
  );

  const openChat = useCallback(
    (prefill?: string) => {
      opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      setError(null);
      setOpen(true);
      if (prefill?.trim()) send(prefill);
    },
    [send],
  );

  /** Close the lightbox. A finished conversation (the member said something, nothing waits for
   * their OK) is concluded in the background so it gets a summary; one with a pending proposal
   * stays open for next time. */
  const close = useCallback(() => {
    const data = cache.get(CHAT)?.data as ChatPayload | undefined;
    setOpen(false);
    if (data?.ended) {
      void mutate(CHAT, undefined, { revalidate: false }); // next open starts fresh
    } else if (data && hasMemberMessage(data) && !hasPendingProposal(data) && !busy) {
      apiSend<ChatPayload>("/api/chat/end")
        .catch(() => null)
        .finally(() => mutate(CHAT, undefined, { revalidate: false }));
    }
    const back = opener.current;
    requestAnimationFrame(() => back?.isConnected && back.focus());
  }, [busy, cache]);

  const showButton = !!session?.member && !open && !pathname.startsWith("/staff");

  return (
    <ChatContext.Provider value={{ openChat }}>
      {children}
      {showButton && (
        <button
          onClick={() => openChat()}
          aria-haspopup="dialog"
          className="fixed right-5 bottom-20 z-40 flex cursor-pointer items-center gap-2.5 rounded-full bg-green px-5 py-3.5 font-medium text-paper shadow-xl transition-transform hover:-translate-y-0.5 hover:bg-green-dark motion-reduce:transition-none"
          style={{ marginRight: "env(safe-area-inset-right, 0px)" }}
        >
          <span aria-hidden className="text-lg">
            ✦
          </span>{" "}
          Ask Mise
        </button>
      )}
      {open && (
        <ChatLightbox
          busy={busy}
          pendingText={pendingText}
          error={error}
          onSend={send}
          onAction={(path, body) => call(path, body)}
          onEnd={() => call("/api/chat/end", undefined, { refresh: false })}
          onNewChat={() => call("/api/chat/new", undefined, { refresh: false })}
          onClose={close}
        />
      )}
    </ChatContext.Provider>
  );
}
