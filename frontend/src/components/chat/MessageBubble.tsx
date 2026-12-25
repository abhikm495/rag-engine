/**
 * @fileoverview Message bubble
 * @description Renders one message (user or assistant)
 */

import { Markdown } from "@/components/Markdown";
import { Citations } from "./Citations";
import type { EnrichedMessage } from "./types";

interface MessageBubbleProps {
  /** Message payload */
  message: EnrichedMessage;
  /** chat ID for citation detail back link */
  chatId?: number;
}

/**
 * Message bubble
 * @description message body and references
 */
export function MessageBubble({ message, chatId }: MessageBubbleProps) {
  const isUser = message.role === "user";
  const assistantWaitingPipeline =
    !isUser &&
    !String(message.content ?? "").trim() &&
    Boolean(message.ragPipeline?.length);

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[92%] md:max-w-2xl rounded-2xl px-4 py-3 ${
          isUser
            ? "bg-accent text-surface rounded-br-md"
            : "border border-border bg-surface text-ink rounded-bl-md shadow-sm"
        }`}
      >
        {/* RAG steps shown in RagPipelineDialog */}
        {isUser ? (
          <Markdown content={message.content} className="md-content-user" />
        ) : (
          <>
            {assistantWaitingPipeline && (
              <p className="text-sm text-muted">Retrieval and embedding in progress—see panel below…</p>
            )}
            {!message.content?.trim() &&
              (!message.ragPipeline || message.ragPipeline.length === 0) && (
                <p className="text-sm text-muted">Waiting for the server…</p>
              )}
            {Boolean(message.content?.trim()) && <Markdown content={message.content} />}
          </>
        )}

        {/* references (assistant only) */}
        {!isUser && message.citations && message.citations.length > 0 && (
          <Citations citations={message.citations} chatId={chatId} />
        )}
      </div>
    </div>
  );
}
