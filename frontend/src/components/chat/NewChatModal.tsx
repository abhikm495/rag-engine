/**
 * @fileoverview New chat modal
 * @description Modal form to create a chat and link knowledge bases
 */

interface KbOption {
  id: number;
  name: string;
}

interface NewChatModalProps {
  /** Whether the modal is open */
  visible: boolean;
  /** Chat title */
  title: string;
  /** setChatTitle */
  onTitleChange: (title: string) => void;
  /** Selected knowledge base IDs */
  selectedKbs: number[];
  /** Toggle knowledge base selection */
  onKbToggle: (kbId: number) => void;
  /** Available knowledge bases */
  kbOptions: KbOption[];
  /** form error */
  error: string;
  /** Whether creation is in progress */
  loading: boolean;
  /** on create click */
  onCreate: () => void;
  /** Cancel button click */
  onCancel: () => void;
}

/**
 * New chat modal
 */
export function NewChatModal({
  visible,
  title,
  onTitleChange,
  selectedKbs,
  onKbToggle,
  kbOptions,
  error,
  loading,
  onCreate,
  onCancel,
}: NewChatModalProps) {
  if (!visible) return null;

  return (
    <div className="fixed inset-0 z-50 flex animate-fade-in items-center justify-center bg-black/50 p-4">
      <div className="max-h-[90vh] w-full max-w-md animate-scale-in overflow-y-auto rounded-xl bg-surface p-6 shadow-xl">
        <h2 className="mb-4 text-lg font-bold text-ink">New chat</h2>

        {/* Error message */}
        {error && (
          <div className="mb-4 px-3 py-2 bg-red-50 border border-red-200 text-red-700 rounded-lg text-sm">
            {error}
          </div>
        )}

        {/* Form body */}
        <div className="space-y-4">
          {/* Chat title */}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-ink">
              Chat title{" "}
              <span className="font-normal text-muted">(optional)</span>
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => onTitleChange(e.target.value)}
              placeholder={'Leave blank for "New chat · M/D H:MM"'}
              className="w-full rounded-lg border border-border px-3.5 py-2.5 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
            />
            <p className="mt-1.5 text-[11px] text-muted">
              Shown in the list; blank generates a timestamped {'"'}New chat{'"'} name.
            </p>
          </div>

          {/* Select knowledge bases */}
          <div>
            <label className="mb-2 block text-sm font-medium text-ink">
              Knowledge bases (multi-select)
            </label>
            <div className="max-h-48 space-y-1 overflow-y-auto rounded-lg border border-border p-2">
              {kbOptions.length === 0 ? (
                <p className="py-4 text-center text-sm text-muted">
                  No knowledge bases yet. Create one and upload documents.
                </p>
              ) : (
                kbOptions.map((kb) => (
                  <label
                    key={kb.id}
                    className="flex cursor-pointer items-center gap-2.5 rounded-lg p-2 transition-colors hover:bg-surface-muted"
                  >
                    <input
                      type="checkbox"
                      checked={selectedKbs.includes(kb.id)}
                      onChange={() => onKbToggle(kb.id)}
                      className="h-4 w-4 rounded border-border text-accent focus:ring-accent"
                    />
                    <span className="text-sm text-ink">{kb.name}</span>
                  </label>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="mt-6 flex justify-end gap-3">
          <button
            onClick={onCancel}
            className="rounded-lg px-4 py-2 text-sm text-muted transition-colors hover:bg-surface-muted"
          >
            Cancel
          </button>
          <button
            onClick={onCreate}
            disabled={loading}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-surface transition-colors hover:bg-accent-hover disabled:opacity-50"
          >
            {loading ? "Creating..." : "Create"}
          </button>
        </div>
      </div>
    </div>
  );
}
