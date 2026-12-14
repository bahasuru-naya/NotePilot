import { useState } from "react";
import {
  Cpu,
  Database,
  Globe,
  Layers,
  Palette,
  Shield,
  Sliders,
} from "lucide-react";
import { AIProvidersSettings } from "@/components/settings/AIProvidersSettings";
import { EmbeddingSettings } from "@/components/settings/EmbeddingSettings";
import { WebSearchSettings } from "@/components/settings/WebSearchSettings";
import { useAppStore } from "@/stores/useAppStore";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

type SettingsTab =
  | "general"
  | "ai-providers"
  | "web-search"
  | "embeddings"
  | "privacy"
  | "appearance"
  | "data";

const TABS: { id: SettingsTab; label: string; icon: typeof Cpu }[] = [
  { id: "ai-providers", label: "AI Providers", icon: Cpu },
  { id: "general", label: "General", icon: Sliders },
  { id: "web-search", label: "Web Search Providers", icon: Globe },
  { id: "embeddings", label: "Embedding Providers", icon: Layers },
  { id: "privacy", label: "Privacy & Security", icon: Shield },
  { id: "appearance", label: "Appearance", icon: Palette },
  { id: "data", label: "Data Management", icon: Database },
];

export function SettingsPage() {
  const [activeTab, setActiveTab] = useState<SettingsTab>("ai-providers");
  const { theme, setTheme, user } = useAppStore();

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Configure LLM providers, security preferences, and workspace appearance.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-border pb-3">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                active
                  ? "bg-primary text-primary-foreground shadow-sm"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {activeTab === "ai-providers" && <AIProvidersSettings />}

      {activeTab === "general" && (
        <Card className="p-6 space-y-4">
          <h2 className="text-lg font-semibold">General Workspace</h2>
          <div className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-lg border border-border p-3.5">
              <p className="text-xs text-muted-foreground">Account Name</p>
              <p className="font-medium">{user?.full_name || "—"}</p>
            </div>
            <div className="rounded-lg border border-border p-3.5">
              <p className="text-xs text-muted-foreground">Email</p>
              <p className="font-medium">{user?.email || "—"}</p>
            </div>
          </div>
        </Card>
      )}

      {activeTab === "web-search" && <WebSearchSettings />}

      {activeTab === "embeddings" && <EmbeddingSettings />}

      {activeTab === "privacy" && (
        <Card className="p-6 space-y-3">
          <h2 className="text-lg font-semibold">Privacy & Security</h2>
          <ul className="list-disc pl-5 space-y-1.5 text-sm text-muted-foreground">
            <li>
              All LLM provider API keys are encrypted at rest with AES-256-GCM
              using a server-side master key.
            </li>
            <li>
              API keys are never stored in browser <code>localStorage</code>,{" "}
              <code>sessionStorage</code>, or returned in full by the backend.
            </li>
            <li>
              Original user notes are preserved immutably and never silently
              overwritten by AI operations.
            </li>
          </ul>
        </Card>
      )}

      {activeTab === "appearance" && (
        <Card className="p-6 space-y-4">
          <h2 className="text-lg font-semibold">Appearance</h2>
          <div className="flex gap-3">
            <Button
              variant={theme === "light" ? "default" : "outline"}
              onClick={() => setTheme("light")}
            >
              Light Mode
            </Button>
            <Button
              variant={theme === "dark" ? "default" : "outline"}
              onClick={() => setTheme("dark")}
            >
              Dark Mode
            </Button>
          </div>
        </Card>
      )}

      {activeTab === "data" && (
        <Card className="p-6 space-y-2">
          <h2 className="text-lg font-semibold">Data Management</h2>
          <p className="text-sm text-muted-foreground">
            NotePilot stores all notes, immutable version snapshots, and
            configurations isolated per user account in PostgreSQL.
          </p>
        </Card>
      )}
    </div>
  );
}
