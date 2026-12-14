import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Layers, RefreshCw } from "lucide-react";
import { knowledgeApi } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";
import type { EmbeddingProviderSummary } from "@/types";

const FALLBACK_EMBEDDINGS: EmbeddingProviderSummary[] = [
  {
    provider_name: "local",
    display_name: "Local Built-in Embeddings",
    requires_api_key: false,
    supports_base_url: false,
    is_default: true,
    selected_model: "notepilot-local-hash-v1",
    base_url: null,
    has_api_key: false,
    masked_api_key: null,
    available_models: [
      {
        id: "notepilot-local-hash-v1",
        display_name: "NotePilot Local Hash (1536d)",
        native_dimensions: 1536,
      },
    ],
  },
];

export function EmbeddingSettings() {
  const queryClient = useQueryClient();
  const { data: providers = FALLBACK_EMBEDDINGS } = useQuery({
    queryKey: ["embedding-providers"],
    queryFn: knowledgeApi.listEmbeddingProviders,
  });

  const [selectedName, setSelectedName] = useState("local");
  const active = useMemo(
    () =>
      providers.find((p) => p.provider_name === selectedName) ??
      providers.find((p) => p.is_default) ??
      providers[0],
    [providers, selectedName]
  );

  const [model, setModel] = useState(active.selected_model);
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState(
    active.base_url || "http://localhost:11434"
  );
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    setModel(active.selected_model);
    setBaseUrl(active.base_url || "http://localhost:11434");
    setApiKey("");
  }, [active.provider_name]);

  const saveMutation = useMutation({
    mutationFn: () =>
      knowledgeApi.saveEmbeddingProvider({
        provider_name: active.provider_name,
        selected_model: model,
        api_key: apiKey.trim() || undefined,
        base_url: active.supports_base_url ? baseUrl.trim() : null,
      }),
    onSuccess: () => {
      setApiKey("");
      setFeedback(
        `Saved ${active.display_name} (${model}) as active embedding provider.`
      );
      queryClient.invalidateQueries({ queryKey: ["embedding-providers"] });
    },
  });

  const reindexMutation = useMutation({
    mutationFn: knowledgeApi.reindex,
    onSuccess: (res) => {
      setFeedback(
        `Re-indexed ${res.indexed_notes} notes (${res.indexed_chunks} chunks) using ${res.provider_name}.`
      );
    },
  });

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {providers.map((p) => (
          <button
            key={p.provider_name}
            type="button"
            onClick={() => {
              setSelectedName(p.provider_name);
              setFeedback(null);
            }}
            className={`rounded-xl border p-3.5 text-left transition ${
              p.provider_name === active.provider_name
                ? "border-primary bg-accent/60 shadow-sm"
                : "border-border bg-card hover:border-primary/40"
            }`}
          >
            <div className="flex items-center justify-between gap-1">
              <span className="text-sm font-semibold">{p.display_name}</span>
              {p.is_default && <Badge>Active</Badge>}
            </div>
            <p className="mt-1 text-xs text-muted-foreground truncate">
              {p.selected_model}
            </p>
          </button>
        ))}
      </div>

      <Card className="p-6 space-y-5">
        <div className="flex items-center gap-2 border-b border-border pb-4">
          <Layers className="h-4 w-4 text-primary" />
          <h2 className="text-lg font-semibold">
            Embedding Provider: {active.display_name}
          </h2>
        </div>

        {feedback && (
          <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
            {feedback}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="space-y-1.5">
            <label htmlFor="embed-model" className="text-xs font-medium">
              Embedding Model
            </label>
            <select
              id="embed-model"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="flex h-9 w-full rounded-lg border border-input bg-background px-3 py-1 text-sm shadow-sm"
            >
              {active.available_models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.display_name}
                </option>
              ))}
            </select>
          </div>

          {active.requires_api_key && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="embed-api-key"
                  className="text-xs font-medium flex items-center gap-1.5"
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  Embedding API Key (Optional if reusing LLM key)
                </label>
                {active.masked_api_key && (
                  <span className="text-[11px] font-mono text-muted-foreground">
                    Saved: {active.masked_api_key}
                  </span>
                )}
              </div>
              <Input
                id="embed-api-key"
                type="password"
                autoComplete="new-password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Enter embedding API key"
              />
            </div>
          )}

          {active.supports_base_url && (
            <div className="space-y-1.5">
              <label htmlFor="embed-base-url" className="text-xs font-medium">
                Ollama Base URL
              </label>
              <Input
                id="embed-base-url"
                type="url"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
              />
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-2.5 pt-2">
          <Button
            type="button"
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending}
          >
            {saveMutation.isPending ? "Saving..." : "Save Embedding Provider"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => reindexMutation.mutate()}
            disabled={reindexMutation.isPending}
          >
            <RefreshCw className="h-4 w-4" />
            {reindexMutation.isPending
              ? "Re-indexing..."
              : "Re-index Knowledge Base"}
          </Button>
        </div>
      </Card>
    </div>
  );
}
