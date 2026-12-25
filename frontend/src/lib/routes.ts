/**
 * Single source for routes, breadcrumbs, router.push
 * Auth via client localStorage; guarded in dashboard layout
 */

export const PATH = {
  home: "/",
  login: "/login",
  register: "/register",
  dashboard: "/dashboard",
  knowledgeBase: "/dashboard/knowledge-base",
  knowledgeBaseNew: "/dashboard/knowledge-base/new",
  knowledgeBaseDetail: (id: string | number) => `/dashboard/knowledge-base/${id}`,
  knowledgeBaseEdit: (id: string | number) => `/dashboard/knowledge-base/${id}/edit`,
  documentDetail: (kbId: string | number, docId: string | number) =>
    `/dashboard/knowledge-base/${kbId}/documents/${docId}`,
  chunkDetail: (kbId: string | number, chunkId: string) =>
    `/dashboard/knowledge-base/${kbId}/chunks/${encodeURIComponent(chunkId)}`,
  chat: "/dashboard/chat",
  evaluation: "/dashboard/evaluation",
  evaluationNew: "/dashboard/evaluation/new",
  evaluationDetail: (id: string | number) => `/dashboard/evaluation/${id}`,
  modelConfig: "/dashboard/model-config",
} as const;

/** Full-bleed main (e.g. chat fullscreen) */
export const DASHBOARD_FULL_BLEED_PATHS: readonly string[] = [PATH.chat];

const STATIC_CRUMB: Record<string, string> = {
  [PATH.dashboard]: "Home",
  [PATH.knowledgeBase]: "Knowledge base",
  [PATH.knowledgeBaseNew]: "New knowledge base",
  [PATH.chat]: "Chat",
  [PATH.evaluation]: "RAG evaluation",
  [PATH.evaluationNew]: "New evaluation",
  [PATH.modelConfig]: "Model configuration",
};

export function breadcrumbsForPath(pathname: string): { label: string; href: string }[] {
  const segments = pathname.split("/").filter(Boolean);
  const crumbs: { label: string; href: string }[] = [];

  for (let i = 0; i < segments.length; i++) {
    const href = "/" + segments.slice(0, i + 1).join("/");
    const mapped = STATIC_CRUMB[href];

    if (mapped) {
      crumbs.push({ label: mapped, href });
    } else if (segments[i] === "edit") {
      crumbs.push({ label: "Edit", href });
    } else if (segments[i] === "documents") {
      continue;
    } else if (i > 0 && segments[i - 1] === "documents") {
      crumbs.push({ label: "Document detail", href });
    } else if (/^\d+$/.test(segments[i])) {
      if (segments[i - 1] === "knowledge-base") {
        crumbs.push({ label: "Knowledge baseDetails", href });
      } else if (segments[i - 1] === "evaluation") {
        crumbs.push({ label: "Evaluation detail", href });
      }
    }
  }
  return crumbs;
}

export function isDashboardFullBleed(pathname: string): boolean {
  return DASHBOARD_FULL_BLEED_PATHS.includes(pathname);
}
