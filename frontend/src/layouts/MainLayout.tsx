import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BookOpen,
  Bot,
  CheckSquare,
  Clock,
  FileText,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Moon,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Settings,
  Sparkles,
  Star,
  Sun,
} from "lucide-react";
import { useAppStore } from "@/stores/useAppStore";
import { authApi } from "@/services/api";
import { cn } from "@/utils/cn";
import { Button } from "@/components/ui/Button";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/notes", label: "All Notes", icon: FileText },
  { to: "/notes?filter=favorites", label: "Favorites", icon: Star },
  { to: "/notes?filter=recent", label: "Recent Notes", icon: Clock },
  { to: "/notes?filter=categories", label: "Categories", icon: FolderKanban },
  { to: "/graph", label: "Knowledge Graph", icon: Network },
  { to: "/assistant", label: "AI Assistant", icon: Bot },
  { to: "/tasks", label: "Tasks", icon: CheckSquare },
  { to: "/flashcards", label: "Flashcards", icon: BookOpen },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function MainLayout() {
  const navigate = useNavigate();
  const {
    user,
    theme,
    leftSidebarOpen,
    rightPanelOpen,
    activeEnhancement,
    relatedNotes,
    toggleTheme,
    toggleLeftSidebar,
    toggleRightPanel,
    clearAuth,
  } = useAppStore();

  const handleLogout = async () => {
    try {
      await authApi.logout();
    } catch {
      // Ignore network error on stateless logout
    }
    clearAuth();
    navigate("/login");
  };

  return (
    <div className="flex h-screen w-full overflow-hidden bg-background text-foreground">
      {/* LEFT SIDEBAR */}
      {leftSidebarOpen && (
        <aside className="flex w-64 shrink-0 flex-col border-r border-border bg-card">
          <div className="flex h-14 items-center justify-between border-b border-border px-4">
            <Link to="/" className="flex items-center gap-2.5 font-semibold">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
                <Sparkles className="h-4 w-4" />
              </div>
              <span className="tracking-tight text-base">NotePilot</span>
            </Link>
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleLeftSidebar}
              aria-label="Collapse sidebar"
            >
              <PanelLeftClose className="h-4 w-4" />
            </Button>
          </div>

          <nav className="flex-1 space-y-1 overflow-y-auto p-3">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                      isActive && !item.to.includes("?")
                        ? "bg-accent text-accent-foreground"
                        : "text-muted-foreground hover:bg-muted hover:text-foreground"
                    )
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          <div className="border-t border-border p-3 space-y-2">
            <div className="flex items-center justify-between rounded-lg bg-muted/60 px-3 py-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold">
                  {user?.full_name || "Workspace User"}
                </p>
                <p className="truncate text-[11px] text-muted-foreground">
                  {user?.email || ""}
                </p>
              </div>
              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={toggleTheme}
                  aria-label="Toggle theme"
                >
                  {theme === "dark" ? (
                    <Sun className="h-4 w-4" />
                  ) : (
                    <Moon className="h-4 w-4" />
                  )}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={handleLogout}
                  aria-label="Log out"
                >
                  <LogOut className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        </aside>
      )}

      {/* MAIN WORKSPACE */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-border bg-card/60 px-4 backdrop-blur">
          <div className="flex items-center gap-2">
            {!leftSidebarOpen && (
              <Button
                variant="ghost"
                size="icon"
                onClick={toggleLeftSidebar}
                aria-label="Open sidebar"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </Button>
            )}
            <span className="text-xs font-medium text-muted-foreground">
              Agentic Personal Knowledge Workspace
            </span>
          </div>

          <div className="flex items-center gap-2">
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-border bg-secondary px-2.5 py-1 text-xs font-medium">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Default LLM:{" "}
              {user?.settings?.default_llm_provider?.toUpperCase() || "GROQ"}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={toggleRightPanel}
              aria-label="Toggle AI panel"
            >
              {rightPanelOpen ? (
                <PanelRightClose className="h-4 w-4" />
              ) : (
                <PanelRightOpen className="h-4 w-4" />
              )}
              <span className="hidden sm:inline">AI Panel</span>
            </Button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>

      {/* COLLAPSIBLE RIGHT AI PANEL */}
      {rightPanelOpen && (
        <aside className="hidden lg:flex w-80 shrink-0 flex-col border-l border-border bg-card">
          <div className="flex h-14 items-center justify-between border-b border-border px-4">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" />
              <span className="text-sm font-semibold">AI Intelligence</span>
            </div>
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleRightPanel}
              aria-label="Close AI panel"
            >
              <PanelRightClose className="h-4 w-4" />
            </Button>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-4 text-sm">
            <div className="rounded-xl border border-border bg-muted/40 p-3.5 space-y-1.5">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Active Provider
              </p>
              <p className="font-medium uppercase">
                {user?.settings?.default_llm_provider || "groq"}
              </p>
            </div>

            {activeEnhancement?.summary_short ? (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  AI Generated Summary
                </p>
                <p className="text-xs leading-relaxed">
                  {activeEnhancement.summary_short}
                </p>
                {activeEnhancement.key_takeaways.length > 0 && (
                  <ul className="list-disc pl-4 space-y-1 text-xs text-muted-foreground">
                    {activeEnhancement.key_takeaways.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                )}
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Enhancement Suggestions
                </p>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Open a note and click <strong>Enhance with AI</strong> to run
                  the LangGraph workflow and inspect summaries, concepts, and
                  extracted tasks.
                </p>
              </div>
            )}

            {activeEnhancement && activeEnhancement.extracted_entities.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Important Concepts
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {activeEnhancement.extracted_entities.map((e, idx) => (
                    <span
                      key={idx}
                      className="rounded-full border border-border bg-secondary px-2 py-0.5 text-[11px]"
                    >
                      {e.name}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {activeEnhancement && activeEnhancement.extracted_tasks.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Extracted Tasks
                </p>
                <ul className="space-y-1.5 text-xs">
                  {activeEnhancement.extracted_tasks.map((t, idx) => (
                    <li
                      key={idx}
                      className="rounded-lg border border-border px-2.5 py-1.5"
                    >
                      {t.title}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {activeEnhancement && activeEnhancement.web_sources?.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Web Research Sources
                </p>
                <ul className="space-y-1.5 text-xs">
                  {activeEnhancement.web_sources.map((src, idx) => (
                    <li key={idx}>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-primary hover:underline line-clamp-1"
                      >
                        {src.title}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {relatedNotes.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Related Notes (Semantic)
                </p>
                <ul className="space-y-1.5 text-xs">
                  {relatedNotes.map((rel) => (
                    <li key={rel.note_id}>
                      <Link
                        to={`/notes?id=${rel.note_id}`}
                        className="block rounded-lg border border-border p-2 hover:border-primary/50 hover:bg-muted/40 transition"
                      >
                        <div className="flex items-center justify-between gap-1 font-medium">
                          <span className="line-clamp-1">{rel.title}</span>
                          <span className="text-[10px] text-muted-foreground">
                            {Math.round(rel.similarity_score * 100)}%
                          </span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-muted-foreground line-clamp-1">
                          {rel.snippet}
                        </p>
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </aside>
      )}
    </div>
  );
}
