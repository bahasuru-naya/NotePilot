import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import {
  CheckSquare,
  Cpu,
  FileText,
  Plus,
  Sparkles,
  Star,
} from "lucide-react";
import { notesApi } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";

export function DashboardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const user = useAppStore((s) => s.user);
  const [quickTitle, setQuickTitle] = useState("");
  const [quickContent, setQuickContent] = useState("");

  const { data: summary, isLoading } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: notesApi.dashboardSummary,
  });

  const quickCreateMutation = useMutation({
    mutationFn: () =>
      notesApi.create({
        title: quickTitle.trim() || "Quick Note",
        content: `<p>${quickContent.trim() || "Start writing..."}</p>`,
        note_type: "general",
      }),
    onSuccess: (created) => {
      setQuickTitle("");
      setQuickContent("");
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      navigate(`/notes?id=${created.id}`);
    },
  });

  const handleQuickCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickTitle.trim() && !quickContent.trim()) return;
    quickCreateMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Welcome back, {user?.full_name?.split(" ")[0] || "Explorer"}
          </h1>
          <p className="text-sm text-muted-foreground">
            Capture unstructured thoughts and turn them into connected knowledge.
          </p>
        </div>
        <Button onClick={() => navigate("/notes")}>
          <Plus className="h-4 w-4" />
          Open Note Workspace
        </Button>
      </div>

      {/* KPI Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4 flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Total Notes
            </p>
            <p className="mt-1 text-2xl font-bold">
              {isLoading ? "—" : summary?.total_notes ?? 0}
            </p>
          </div>
          <div className="rounded-lg bg-accent p-2.5 text-accent-foreground">
            <FileText className="h-5 w-5" />
          </div>
        </Card>

        <Card className="p-4 flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Favorites
            </p>
            <p className="mt-1 text-2xl font-bold">
              {isLoading ? "—" : summary?.favorite_notes ?? 0}
            </p>
          </div>
          <div className="rounded-lg bg-amber-500/10 p-2.5 text-amber-500">
            <Star className="h-5 w-5" />
          </div>
        </Card>

        <Card className="p-4 flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Recently Enhanced
            </p>
            <p className="mt-1 text-2xl font-bold">
              {isLoading ? "—" : summary?.recently_enhanced_count ?? 0}
            </p>
          </div>
          <div className="rounded-lg bg-indigo-500/10 p-2.5 text-indigo-500">
            <Sparkles className="h-5 w-5" />
          </div>
        </Card>

        <Card className="p-4 flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Pending Tasks
            </p>
            <p className="mt-1 text-2xl font-bold">
              {isLoading ? "—" : summary?.pending_tasks_count ?? 0}
            </p>
          </div>
          <div className="rounded-lg bg-emerald-500/10 p-2.5 text-emerald-500">
            <CheckSquare className="h-5 w-5" />
          </div>
        </Card>
      </div>

      {/* Quick Capture & Active Provider */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Quick Note Capture</h2>
            <Badge>Preserves Original Content</Badge>
          </div>
          <form onSubmit={handleQuickCreate} className="space-y-3">
            <Input
              placeholder="Note title (e.g., Distributed Systems Lecture 4)"
              value={quickTitle}
              onChange={(e) => setQuickTitle(e.target.value)}
            />
            <textarea
              rows={4}
              placeholder="Paste unstructured notes, meeting highlights, or research ideas..."
              value={quickContent}
              onChange={(e) => setQuickContent(e.target.value)}
              className="w-full rounded-lg border border-input bg-background p-3 text-sm shadow-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <div className="flex justify-end">
              <Button type="submit" disabled={quickCreateMutation.isPending}>
                <Plus className="h-4 w-4" />
                {quickCreateMutation.isPending ? "Saving..." : "Create & Edit"}
              </Button>
            </div>
          </form>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-primary" />
            <h2 className="text-base font-semibold">Default AI Provider</h2>
          </div>
          <div className="rounded-lg border border-border bg-muted/40 p-3.5 space-y-1">
            <p className="text-xs text-muted-foreground">Active Provider</p>
            <p className="text-sm font-semibold uppercase">
              {summary?.default_llm_provider || "groq"}
            </p>
            <p className="text-xs text-muted-foreground">
              Model: {summary?.default_llm_model || "openai/gpt-oss-120b"}
            </p>
          </div>
          <p className="text-xs text-muted-foreground leading-relaxed">
            Groq is selected by default on new installations. Configure encrypted
            API keys for Groq, OpenAI, Claude, Gemini, or Ollama in Settings
            (Phase 2).
          </p>
          <Button
            variant="outline"
            size="sm"
            className="w-full"
            onClick={() => navigate("/settings")}
          >
            View AI Settings
          </Button>
        </Card>
      </div>

      {/* Recent Notes */}
      <Card className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold">Recent Notes</h2>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate("/notes")}
          >
            View all
          </Button>
        </div>

        {summary?.recent_notes?.length ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {summary.recent_notes.map((note) => (
              <button
                key={note.id}
                type="button"
                onClick={() => navigate(`/notes?id=${note.id}`)}
                className="rounded-xl border border-border bg-background p-4 text-left transition hover:border-primary/50 hover:shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="font-medium text-sm line-clamp-1">
                    {note.title}
                  </p>
                  {note.is_favorite && (
                    <Star className="h-3.5 w-3.5 shrink-0 fill-amber-400 text-amber-400" />
                  )}
                </div>
                <p className="mt-1 text-xs text-muted-foreground line-clamp-2">
                  {note.current_content.replace(/<[^>]+>/g, " ").trim() ||
                    "Empty note"}
                </p>
                <div className="mt-3 flex items-center justify-between text-[11px] text-muted-foreground">
                  <span className="capitalize">{note.note_type}</span>
                  <span>
                    {new Date(note.updated_at).toLocaleDateString()}
                  </span>
                </div>
              </button>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            No notes yet. Use Quick Note Capture above to create your first note.
          </p>
        )}
      </Card>
    </div>
  );
}
