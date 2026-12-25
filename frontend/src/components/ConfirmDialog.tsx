/**
 * @fileoverview Confirmation dialog component
 * @description Modal dialog for dangerous actions requiring confirmation
 *
 * @example
 * <ConfirmDialog
 *   open={showDeleteConfirm}
 *   title="Delete confirmation"
 *   description="Are you sure you want to delete this item? This cannot be undone."
 *   confirmText="Delete"
 *   variant="danger"
 *   onConfirm={handleDelete}
 *   onCancel={() => setShowDeleteConfirm(false)}
 * />
 */

"use client";

import { useEffect, useRef } from "react";

interface ConfirmDialogProps {
  /** Whether dialog is open */
  open: boolean;
  /** Title */
  title: string;
  /** Description text */
  description?: string;
  /** Confirm button label */
  confirmText?: string;
  /** Cancel button label */
  cancelText?: string;
  /** Variant: danger (red) or default */
  variant?: "danger" | "default";
  /** Loading state */
  loading?: boolean;
  /** Confirm callback */
  onConfirm: () => void;
  /** Cancel callback */
  onCancel: () => void;
}

/**
 * Confirmation dialog component
 *
 * @description Modal with Enter to confirm and Escape to cancel
 */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmText = "Confirm",
  cancelText = "Cancel",
  variant = "default",
  loading = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const confirmRef = useRef<HTMLButtonElement>(null);

  // Focus confirm button on open; handle keyboard
  useEffect(() => {
    if (open) {
      confirmRef.current?.focus();

      const handler = (e: KeyboardEvent) => {
        if (e.key === "Escape") onCancel();
      };

      document.addEventListener("keydown", handler);
      return () => document.removeEventListener("keydown", handler);
    }
  }, [open, onCancel]);

  if (!open) return null;

  // Button styles
  const btnClass =
    variant === "danger"
      ? "bg-red-600 hover:bg-red-700 focus:ring-red-500"
      : "bg-accent hover:bg-accent-hover focus:ring-accent";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 animate-fade-in"
        onClick={onCancel}
        aria-hidden="true"
      />

      {/* Dialog content */}
      <div
        className="relative w-full max-w-sm animate-scale-in rounded-xl bg-surface p-6 shadow-xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dialog-title"
      >
        <h3 id="dialog-title" className="text-lg font-semibold text-ink">
          {title}
        </h3>

        {description && (
          <p className="mt-2 text-sm leading-relaxed text-muted">
            {description}
          </p>
        )}

        <div className="mt-6 flex justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            disabled={loading}
            className="rounded-lg px-4 py-2 text-sm font-medium text-ink transition-colors hover:bg-surface-muted disabled:opacity-50"
          >
            {cancelText}
          </button>
          <button
            type="button"
            ref={confirmRef}
            onClick={onConfirm}
            disabled={loading}
            className={`rounded-lg px-4 py-2 text-sm font-medium text-surface transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${btnClass}`}
          >
            {loading ? "Processing..." : confirmText}
          </button>
        </div>
      </div>
    </div>
  );
}
