"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { knowledgeBaseApi, chatApi, evaluationApi, ApiError } from "@/lib/api";
import { PATH } from "@/lib/routes";
import { BookIcon, ChatIcon, ChartBarIcon, PlusIcon } from "@/components/icons";
import { DashboardSkillCard } from "@/components/dashboard/DashboardSkillCard";

/** Align with list GET APIs: length when backend returns a JSON array */
function countListItems(data: unknown): number {
  if (Array.isArray(data)) return data.length;
  return 0;
}

const modules = [
  { href: PATH.knowledgeBase, icon: BookIcon, title: "Knowledge base", desc: "Documents & index", key: "kb" as const },
  { href: PATH.chat, icon: ChatIcon, title: "Chat", desc: "RAG Q&A", key: "chat" as const },
  { href: PATH.evaluation, icon: ChartBarIcon, title: "RAG evaluation", desc: "Retrieval & generation", key: "eval" as const },
];

const quickLinks = [
  { href: PATH.knowledgeBaseNew, label: "New knowledge base", icon: PlusIcon, primary: true },
  { href: PATH.chat, label: "Open chat", icon: ChatIcon, primary: false },
  { href: PATH.evaluationNew, label: "New evaluation", icon: ChartBarIcon, primary: false },
];

export default function DashboardPage() {
  const router = useRouter();
  const [stats, setStats] = useState<{ kb: number; chat: number; eval: number } | null>(null);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) {
      router.replace(PATH.login);
      return;
    }

    (async () => {
      try {
        const [kbList, chatList, evalList] = await Promise.all([
          knowledgeBaseApi.list(),
          chatApi.list(),
          evaluationApi.list(),
        ]);
        setStats({
          kb: countListItems(kbList),
          chat: countListItems(chatList),
          eval: countListItems(evalList),
        });
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          router.replace(PATH.login);
        }
      }
    })();
  }, [router]);

  const loading = stats === null;

  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="font-display text-2xl font-semibold text-ink">Workspace</h1>
      <p className="mt-1 text-sm text-muted">Shortcuts and counts at a glance</p>

      <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {modules.map((m) => (
          <DashboardSkillCard
            key={m.href}
            href={m.href}
            title={m.title}
            desc={m.desc}
            icon={m.icon}
            loading={loading}
            count={stats ? stats[m.key] : null}
          />
        ))}
      </div>

      <section className="mt-10 rounded-xl border border-border bg-surface p-5">
        <h2 className="text-sm font-semibold text-ink">Quick actions</h2>
        <div className="mt-4 flex flex-wrap gap-2">
          {quickLinks.map((q) => (
            <Link
              key={q.href}
              href={q.href}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
                q.primary
                  ? "bg-accent text-surface hover:bg-accent-hover"
                  : "border border-border bg-surface-muted text-ink hover:bg-border/40"
              }`}
            >
              <q.icon className="h-4 w-4" />
              {q.label}
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
