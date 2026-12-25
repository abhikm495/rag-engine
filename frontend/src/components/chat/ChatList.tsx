/**
 * @fileoverview Chat list
 * @description Chat history with new chat and delete actions
 */

"use client";
import { Chat } from "@/lib/api";
import { PlusIcon, TrashIcon } from "@/components/icons";

interface ChatListProps {
  /** Chats */
  chats: Chat[];
  /** Currently selected chat */
  currentChat: Chat | null;
  /** onSelectChat handler */
  onSelectChat: (chat: Chat) => void;
  /** Handler for deleting a chat */
  onDeleteChat: (chat: Chat) => void;
  /** onNewChat click handler */
  onNewChat: () => void;
  /** Whether the list is loading */
  loading?: boolean;
  /** Multi-select: selected chat IDs */
  selectedIds?: number[];
  /** Multi-select: toggle selection */
  onToggleSelect?: (chat: Chat) => void;
  /** Multi-select: select all in list */
  onSelectAll?: () => void;
  /** Multi-select: open batch delete confirm */
  onBatchDelete?: () => void;
}

/**
 * Chat list
 */
export function ChatList({
  chats,
  currentChat,
  onSelectChat,
  onDeleteChat,
  onNewChat,
  loading = false,
  selectedIds = [],
  onToggleSelect,
  onSelectAll,
  onBatchDelete,
}: ChatListProps) {
  const selectionEnabled = Boolean(onToggleSelect && onSelectAll && onBatchDelete);

  return (
    <>
      {/* New chat button */}
      <div className="border-b border-border p-3">
        <button
          onClick={onNewChat}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-surface transition-colors hover:bg-accent-hover"
        >
          <PlusIcon className="w-4 h-4" />
          New chat
        </button>
      </div>

      {selectionEnabled && chats.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-3 py-2">
          <button
            type="button"
            onClick={onSelectAll}
            className="rounded border border-border px-2 py-1 text-xs text-muted hover:bg-surface-muted hover:text-ink"
          >
            Select all
          </button>
          <button
            type="button"
            onClick={onBatchDelete}
            disabled={selectedIds.length === 0}
            className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded border border-red-200 hover:bg-red-50 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Batch delete ({selectedIds.length})
          </button>
        </div>
      )}

      {/* Chats */}
      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {loading ? (
          <div className="p-4 text-center text-sm text-muted">
            Loading...
          </div>
        ) : chats.length === 0 ? (
          <div className="p-4 text-center text-sm text-muted">
            No chats yet
          </div>
        ) : (
          <div className="p-2 space-y-0.5">
            {chats.map((chat) => (
              <div
                key={chat.id}
                onClick={() => onSelectChat(chat)}
                className={`group cursor-pointer rounded-lg p-3 transition-colors ${
                  currentChat?.id === chat.id
                    ? "bg-accent-muted text-accent"
                    : "text-ink hover:bg-surface-muted"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    {selectionEnabled && (
                      <input
                        type="checkbox"
                        className="flex-shrink-0 rounded border-border text-accent focus:ring-accent"
                        checked={selectedIds.includes(chat.id)}
                        onChange={(e) => {
                          e.stopPropagation();
                          onToggleSelect?.(chat);
                        }}
                        onClick={(e) => e.stopPropagation()}
                        aria-label={`Select ${chat.title}`}
                      />
                    )}
                    <span className="text-sm font-medium truncate flex-1">
                      {chat.title}
                    </span>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteChat(chat);
                    }}
                    className="flex-shrink-0 p-1 text-muted opacity-0 transition-all group-hover:opacity-100 hover:text-red-500"
                    title="Delete chat"
                  >
                    <TrashIcon className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="mt-1 text-xs text-muted">
                  {new Date(chat.created_at).toLocaleDateString("en-US")}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
