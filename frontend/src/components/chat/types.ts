/**
 * @fileoverview extended chat message types shared with useChatSession/MessageBubble
 */

import type { ChatMessage } from "@/lib/api";

export interface RagPipelineStep {
  id: string;
  label: string;
  done?: boolean;
}

export interface EnrichedMessage extends ChatMessage {
  citations?: Array<{
    index: number;
    page_content: string;
    metadata: Record<string, unknown>;
  }>;
  _clientId?: string;
  /** RAG steps during streaming; dropped before persist */
  ragPipeline?: RagPipelineStep[];
}
