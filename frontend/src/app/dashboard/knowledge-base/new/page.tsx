/**
 * @fileoverview New knowledge base page
 * @description Create a knowledge base with name and description
 */

"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { knowledgeBaseApi, ApiError } from "@/lib/api";
import { PATH } from "@/lib/routes";
import { ArrowLeftIcon } from "@/components/icons";

export default function NewKnowledgeBasePage() {
  const router = useRouter();

  // ==================== State ====================

  /** Knowledge base name */
  const [name, setName] = useState("");
  /** Knowledge baseDescription */
  const [description, setDescription] = useState("");
  /** parent-child chunking (matches backend KB field) */
  const [parentChildChunking, setParentChildChunking] = useState(false);
  /** Error */
  const [error, setError] = useState("");
  /** Submit state */
  const [loading, setLoading] = useState(false);

  // ==================== Event handlers ====================

  /**
   * Submit form
   */
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    // Validation
    if (!name.trim()) {
      setError("Knowledge base name is required");
      return;
    }

    setLoading(true);
    setError("");

    try {
      await knowledgeBaseApi.create({
        name: name.trim(),
        description: description.trim() || null,
        parent_child_chunking: parentChildChunking,
      });
      router.push(PATH.knowledgeBase);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed. Please try again later.");
    } finally {
      setLoading(false);
    }
  };

  // ==================== Render ====================

  return (
    <div className="max-w-2xl mx-auto">
      {/* Back link */}
      <div className="mb-6">
        <Link
          href={PATH.knowledgeBase}
          className="text-sm text-muted hover:text-ink transition-colors inline-flex items-center gap-1"
        >
          <ArrowLeftIcon className="w-4 h-4" />
          Back to list
        </Link>
        <h1 className="text-2xl font-bold text-ink mt-2">New knowledge base</h1>
      </div>

      {/* Form */}
      <form
        onSubmit={handleSubmit}
        className="bg-surface rounded-lg border border-border p-6 space-y-5"
      >
        {/* Name */}
        <div>
          <label className="block text-sm font-medium text-ink mb-1.5">
            Knowledge base name <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Product manual, internal policy (required)"
            maxLength={255}
            className="w-full border border-border rounded-lg px-3 py-2.5 text-sm text-ink placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent"
          />
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-border bg-surface-muted/80 p-3">
          <input
            id="kb-pc-new"
            type="checkbox"
            checked={parentChildChunking}
            onChange={(e) => setParentChildChunking(e.target.checked)}
            className="mt-0.5 rounded border-border"
          />
          <label htmlFor="kb-pc-new" className="text-sm text-ink">
            <span className="font-medium">Parent-child chunking</span>
            <span className="mt-0.5 block text-xs text-muted">
              Child chunks embed; parents in MySQL. Enable parent-child expansion in chat to answer with parent text.
            </span>
          </label>
        </div>

        {/* Description */}
        <div>
          <label className="block text-sm font-medium text-ink mb-1.5">
            Description
          </label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Optional; describe scope or purpose for later reference"
            rows={4}
            className="w-full border border-border rounded-lg px-3 py-2.5 text-sm text-ink placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent resize-none"
          />
        </div>

        {/* Error message */}
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
            {error}
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-3 pt-2">
          <button
            type="submit"
            disabled={loading}
            className="bg-accent text-surface px-5 py-2.5 rounded-lg text-sm font-medium hover:bg-accent-hover transition-colors disabled:cursor-not-allowed disabled:bg-border"
          >
            {loading ? "Creating..." : "Create knowledge base"}
          </button>
          <Link
            href={PATH.knowledgeBase}
            className="px-5 py-2.5 rounded-lg text-sm font-medium text-muted hover:bg-surface-muted transition-colors"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
