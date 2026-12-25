/**
 * @fileoverview Chat component exports
 * @description Re-exports chat components and types
 */

export type { EnrichedMessage, RagPipelineStep } from "./types";

// Components
export { ChatList } from "./ChatList";
export { Citations } from "./Citations";
export { MessageBubble } from "./MessageBubble";
export { LoadingDots } from "./LoadingDots";
export { RagProgressPanel } from "./RagProgressPanel";
export { RagPipelineDialog, filterRagPipelineStepsByOptions } from "./RagPipelineDialog";
export { NewChatModal } from "./NewChatModal";
export { RagOptionsBar } from "./RagOptionsBar";

// types grouped to avoid module resolution issues
export interface KbOption {
  id: number;
  name: string;
}

