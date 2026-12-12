"use client";

import { Dialog } from "@base-ui/react/dialog";

import { ChatWindow } from "@/features/chat/chat-window";

/**
 * The one shared assistant. Kept mounted while closed so the conversation, an in-flight reply
 * and the composer text survive closing and reopening. Base UI supplies the dialog semantics:
 * focus trap, Escape to close, scroll lock, inert background and focus return to the opener.
 */
export function AssistantDrawer({
  open,
  onOpenChange,
  prefill,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  prefill?: { text: string; nonce: number };
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange} modal>
      <Dialog.Portal keepMounted>
        <Dialog.Backdrop className="fixed inset-0 z-50 bg-foreground/30 backdrop-blur-[2px] transition-opacity duration-300 data-ending-style:opacity-0 data-starting-style:opacity-0" />
        <Dialog.Popup
          aria-label="AutoMate AI assistant"
          className="fixed inset-y-0 right-0 z-50 flex h-dvh w-full flex-col border-l bg-card shadow-float outline-none transition-transform duration-300 ease-[cubic-bezier(0.2,0.7,0.2,1)] data-ending-style:translate-x-full data-starting-style:translate-x-full sm:w-[28rem] lg:w-[30rem] xl:w-[32.5rem]"
        >
          <Dialog.Title className="sr-only">AutoMate AI assistant</Dialog.Title>
          <Dialog.Description className="sr-only">Chat with the showroom assistant about cars, prices and test drives.</Dialog.Description>
          <ChatWindow variant="drawer" prefill={prefill} onClose={() => onOpenChange(false)} />
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
