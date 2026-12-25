/**
 * @fileoverview Markdown RenderComponents
 * @description Render Markdown to safe HTML with code, quotes, lists
 *
 * Supported syntax:
 * - Title（h1-h6)
 * - Bold, italic, inline code
 * - Links (safe attributes)
 * - Blockquotes
 * - Ordered and unordered lists
 * - Fenced code blocks with language
 * - Horizontal rules
 * - Citation markers [citation:N] for RAG chat
 */

"use client";

import { useMemo, useRef, useEffect } from "react";

/**
 * HTML escape
 * @description Prevent XSS
 */
function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/**
 * Render inline elements
 * @description Bold, italic, code, links, citations
 */
function renderInline(text: string): string {
  let result = escapeHtml(text);

  // Bold **text**
  result = result.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");

  // Italic *text* or _text_
  result = result.replace(/\*(.+?)\*/g, "<em>$1</em>");
  result = result.replace(/_(.+?)_/g, "<em>$1</em>");

  // Strikethrough ~~text~~
  result = result.replace(/~~(.+?)~~/g, "<del>$1</del>");

  // Inline code `code`
  result = result.replace(/`([^`]+)`/g, '<code class="md-inline-code">$1</code>');

  // Links [text](url) — safe protocols only
  const safeProtocols = /^(https?:|mailto:|#)/i;
  result = result.replace(
    /\[([^\]]+)\]\(([^)]+)\)/g,
    (_, linkText, url) => {
      const trimmed = url.trim();
      const safeText = escapeHtml(linkText);
      if (safeProtocols.test(trimmed)) {
        return `<a href="${escapeHtml(trimmed)}" target="_blank" rel="noopener noreferrer" class="md-link">${safeText}</a>`;
      }
      return safeText; // Unsafe URLs render as plain text
    },
  );

  // RAG citation [citation:N]
  result = result.replace(
    /\[citation:(\d+)\]/g,
    '<sup class="md-citation">[$1]</sup>',
  );

  return result;
}

/**
 * Markdown to HTML
 * @description Parse Markdown to safe HTML string
 */
function markdownToHtml(md: string): string {
  const lines = md.split("\n");
  const html: string[] = [];
  let inCodeBlock = false;
  let codeLang = "";
  let codeLines: string[] = [];
  let inList = false;
  let listType: "ul" | "ol" = "ul";
  let inTable = false;
  let tableHeaders: string[] = [];
  let tableRows: string[][] = [];

  /**
   * Close list
   */
  const flushList = () => {
    if (inList) {
      html.push(`</${listType}>`);
      inList = false;
    }
  };

  /**
   * Close table
   */
  const flushTable = () => {
    if (inTable) {
      const headerCells = tableHeaders
        .map((h) => `<th class="md-th">${h}</th>`)
        .join("");
      const bodyRows = tableRows
        .map(
          (row) =>
            `<tr>${row.map((cell) => `<td class="md-td">${cell}</td>`).join("")}</tr>`,
        )
        .join("");
      html.push(
        `<table class="md-table"><thead><tr>${headerCells}</tr></thead><tbody>${bodyRows}</tbody></table>`,
      );
      inTable = false;
      tableHeaders = [];
      tableRows = [];
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    // ========== Code block ==========
    if (inCodeBlock) {
      if (line.trimEnd() === "```") {
        inCodeBlock = false;
        const langClass = codeLang ? ` language-${codeLang}` : "";
        html.push(
          `<div class="md-code-block"><div class="md-code-header"><span class="md-code-lang${langClass}">${escapeHtml(codeLang || "code")}</span><button class="md-code-copy" onclick="navigator.clipboard.writeText(this.nextElementSibling.textContent)">Copy</button></div><pre><code class="md-code${langClass}">${escapeHtml(codeLines.join("\n"))}</code></pre></div>`,
        );
        codeLines = [];
      } else {
        codeLines.push(line);
      }
      continue;
    }

    // Start code block
    if (line.startsWith("```")) {
      flushList();
      flushTable();
      inCodeBlock = true;
      codeLang = line.slice(3).trim();
      codeLines = [];
      continue;
    }

    // ========== Title ==========
    const headingMatch = line.match(/^(#{1,6})\s+(.+)$/);
    if (headingMatch) {
      flushList();
      flushTable();
      const level = headingMatch[1].length;
      html.push(
        `<h${level} class="md-h${level}">${renderInline(headingMatch[2])}</h${level}>`,
      );
      continue;
    }

    // ========== Horizontal rules ==========
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(line.trim())) {
      flushList();
      flushTable();
      html.push('<hr class="md-hr"/>');
      continue;
    }

    // ========== Tables ==========
    // Header row | col1 | col2 |
    if (/^\|.*\|$/.test(line.trim()) && !inTable) {
      const cells = line
        .trim()
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      if (cells.every((c) => c.match(/^-+$/))) {
        // Separator |---|---|
        continue;
      }
      flushList();
      flushTable();
      inTable = true;
      tableHeaders = cells;
      continue;
    }

    // Table data row
    if (/^\|.*\|$/.test(line.trim()) && inTable) {
      const cells = line
        .trim()
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      if (cells.every((c) => c.match(/^-+$/))) {
        continue;
      }
      tableRows.push(cells);
      continue;
    }

    // Blank line closes table
    if (line.trim() === "" && inTable) {
      flushTable();
      continue;
    }

    // ========== Unordered list ==========
    const ulMatch = line.match(/^(\s*)[-*+]\s+(.+)$/);
    if (ulMatch) {
      flushTable();
      if (!inList || listType !== "ul") {
        flushList();
        html.push('<ul class="md-ul">');
        inList = true;
        listType = "ul";
      }
      html.push(`<li class="md-li">${renderInline(ulMatch[2])}</li>`);
      continue;
    }

    // ========== Ordered list ==========
    const olMatch = line.match(/^(\s*)\d+\.\s+(.+)$/);
    if (olMatch) {
      flushTable();
      if (!inList || listType !== "ol") {
        flushList();
        html.push('<ol class="md-ol">');
        inList = true;
        listType = "ol";
      }
      html.push(`<li class="md-li">${renderInline(olMatch[2])}</li>`);
      continue;
    }

    // ========== Blockquotes ==========
    if (line.startsWith("> ")) {
      flushList();
      flushTable();
      html.push(
        `<blockquote class="md-blockquote">${renderInline(line.slice(2))}</blockquote>`,
      );
      continue;
    }

    // ========== Blank line ==========
    if (line.trim() === "") {
      flushList();
      flushTable();
      continue;
    }

    // ========== Paragraph ==========
    flushList();
    flushTable();
    html.push(`<p class="md-p">${renderInline(line)}</p>`);
  }

  // Flush open code block
  if (inCodeBlock) {
    html.push(
      `<div class="md-code-block"><div class="md-code-header">${escapeHtml(codeLang || "code")}</div><pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre></div>`,
    );
  }

  flushList();
  flushTable();

  return html.join("");
}

// ==================== Component props ====================

interface MarkdownProps {
  /** Markdown source */
  content: string;
  /** Extra class names */
  className?: string;
}

/**
 * Markdown RenderComponents
 * @description Render Markdown content to safe HTML
 *
 * @example
 * <Markdown content="# Hello\n\nThis is **bold** text." />
 */
export function Markdown({ content, className = "" }: MarkdownProps) {
  const html = useMemo(() => markdownToHtml(content), [content]);
  const containerRef = useRef<HTMLDivElement>(null);

  // Copy button via event delegation
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const handleClick = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (target.classList.contains("md-code-copy")) {
        const code = target.nextElementSibling?.querySelector("code")?.textContent;
        if (code) {
          navigator.clipboard.writeText(code);
          const originalText = target.textContent;
          target.textContent = "Copied";
          setTimeout(() => {
            target.textContent = originalText;
          }, 1500);
        }
      }
    };

    container.addEventListener("click", handleClick);
    return () => container.removeEventListener("click", handleClick);
  }, []);

  return (
    <div
      ref={containerRef}
      className={`md-content ${className}`}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
