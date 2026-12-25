/**
 * @fileoverview cache of evaluation task IDs known to be missing on detail page
 * @description sessionStorage of 404 taskIds to avoid repeat requests on back navigation
 */

/** In-memory task IDs confirmed missing(lost on HMR) */
export const knownMissingTaskIds = new Set<number>();

const MISSING_STORAGE_KEY = "rag_eval_missing_task_ids";

export function readMissingIdsFromStorage(): Set<number> {
  if (typeof window === "undefined") return new Set();
  try {
    const raw = sessionStorage.getItem(MISSING_STORAGE_KEY);
    if (!raw) return new Set();
    const arr = JSON.parse(raw) as unknown;
    return new Set(Array.isArray(arr) ? arr.map(Number).filter((n) => !Number.isNaN(n)) : []);
  } catch {
    return new Set();
  }
}

export function addMissingIdToStorage(id: number) {
  if (typeof window === "undefined") return;
  const s = readMissingIdsFromStorage();
  s.add(id);
  sessionStorage.setItem(MISSING_STORAGE_KEY, JSON.stringify(Array.from(s)));
}

export function removeMissingIdFromStorage(id: number) {
  if (typeof window === "undefined") return;
  const s = readMissingIdsFromStorage();
  s.delete(id);
  sessionStorage.setItem(MISSING_STORAGE_KEY, JSON.stringify(Array.from(s)));
}
