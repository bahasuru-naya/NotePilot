import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Globe,
  KeyRound,
  PlugZap,
  Trash2,
  XCircle,
} from "lucide-react";
import { searchProvidersApi } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";
import type { SearchProviderSummary } from "@/types";

const FALLBACK_SEARCH: SearchProviderSummary[] = [
  {
    provider_name: "tavily",
    display_name: "Tavily Search",
    is_default: true,
    auto_search_enabled: false,
    max_results: 5,
    search_trigger_mode: "auto",
    has_api_key: false,
    masked_api_key: null,
    last_test_status: "untested",
  },
];

export function WebSearchSettings() {
  const queryClient = useQueryClient();
  const { data: providers = FALLBACK_SEARCH } = useQuery({
    queryKey: ["search-providers"],
    queryFn: searchProvidersApi.list,
  });

  const [selectedName, setSelectedName] = useState("tavily");
  const active = useMemo(
    () =>
      providers.find((p) => p.provider_name === selectedName) ??
      providers.find((p) => p.is_default) ??
      providers[0],
    [providers, selectedName]
  );

  const [apiKey, setApiKey] = useState("");
  const [autoSearch, setAutoSearch] = useState(active.auto_search_enabled);
  const [maxResults, setMaxResults] = useState(active.max_results);
  const [triggerMode, setTriggerMode] = useState<"auto" | "always" | "manual">(
    (active.search_trigger_mode as "auto" | "always" | "manual") || "auto"
  );
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    setApiKey("");
    setAutoSearch(active.auto_search_enabled);
    setMaxResults(active.max_results);
    setTriggerMode(
      (active.search_trigger_mode as "auto" | "always" | "manual") || "auto"
    );
  }, [active.provider_name]);

  const saveMutation = useMutation({
    mutationFn: () =>
      searchProvidersApi.save({
        provider_name: active.provider_name,
        api_key: apiKey.trim() || undefined,
        auto_search_enabled: autoSearch,
        max_results: Number(maxResults),
        search_trigger_mode: triggerMode,
        set_as_default: true,
      }),
    onSuccess: (updated) => {
      setApiKey("");
      setFeedback({
        type: "success",
        text: `${updated.display_name} settings encrypted and saved.`,
      });
      queryClient.invalidateQueries({ queryKey: ["search-providers"] });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to save settings.",
      });
    },
  });

  const testMutation = useMutation({
    mutationFn: () =>
      searchProvidersApi.test(active.provider_name, apiKey.trim() || undefined),
    onSuccess: (res) => {
      setFeedback({
        type: res.success ? "success" : "error",
        text: res.success
          ? `${res.message} (${res.latency_ms} ms)`
          : res.message,
      });
      queryClient.invalidateQueries({ queryKey: ["search-providers"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => searchProvidersApi.deleteCredentials(active.provider_name),
    onSuccess: () => {
      setApiKey("");
      setFeedback({
        type: "success",
        text: `Removed stored API key for ${active.display_name}.`,
      });
      queryClient.invalidateQueries({ queryKey: ["search-providers"] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-3">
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
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold">{p.display_name}</span>
              {p.is_default && <Badge>Default</Badge>}
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {p.has_api_key ? `Key: ${p.masked_api_key}` : "Key not configured"}
            </p>
          </button>
        ))}
      </div>

      <Card className="p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-4">
          <div>
            <div className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-primary" />
              <h2 className="text-lg font-semibold">
                Search Provider: {active.display_name}
              </h2>
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              Retrieved webpages are treated as untrusted data and external facts
              always carry clickable source citations.
            </p>
          </div>
          {active.last_test_status === "connected" ? (
            <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="mr-1 h-3 w-3" />
              Connected
            </Badge>
          ) : active.last_test_status === "failed" ? (
            <Badge className="border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-400">
              <XCircle className="mr-1 h-3 w-3" />
              Failed
            </Badge>
          ) : (
            <Badge>Untested</Badge>
          )}
        </div>

        {feedback && (
          <div
            className={`rounded-lg border px-3.5 py-2.5 text-xs ${
              feedback.type === "success"
                ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300"
            }`}
          >
            {feedback.text}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label
                htmlFor="search-api-key"
                className="text-xs font-medium flex items-center gap-1.5"
              >
                <KeyRound className="h-3.5 w-3.5" />
                Search API Key
              </label>
              {active.has_api_key && active.masked_api_key && (
                <span className="text-[11px] font-mono text-muted-foreground">
                  Saved: {active.masked_api_key}
                </span>
              )}
            </div>
            <div className="flex gap-2">
              <Input
                id="search-api-key"
                type="password"
                autoComplete="new-password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={`Enter ${active.display_name} API key`}
              />
              {active.has_api_key && (
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  aria-label="Remove search API key"
                  onClick={() => deleteMutation.mutate()}
                >
                  <Trash2 className="h-4 w-4 text-red-500" />
                </Button>
              )}
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="search-max-results" className="text-xs font-medium">
              Maximum Search Results (1–10)
            </label>
            <Input
              id="search-max-results"
              type="number"
              min={1}
              max={10}
              value={maxResults}
              onChange={(e) => setMaxResults(Number(e.target.value))}
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="search-trigger-mode" className="text-xs font-medium">
              When Agent Searches the Web
            </label>
            <select
              id="search-trigger-mode"
              value={triggerMode}
              onChange={(e) =>
                setTriggerMode(e.target.value as "auto" | "always" | "manual")
              }
              className="flex h-9 w-full rounded-lg border border-input bg-background px-3 py-1 text-sm shadow-sm"
            >
              <option value="auto">
                Auto (skip simple personal reminders)
              </option>
              <option value="always">Always when researching</option>
              <option value="manual">Manual toggle per note only</option>
            </select>
          </div>

          <div className="flex items-center pt-5">
            <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={autoSearch}
                onChange={(e) => setAutoSearch(e.target.checked)}
              />
              Enable automatic web research during enhancement
            </label>
          </div>
        </div>

        <div className="flex flex-wrap gap-2.5 pt-2">
          <Button
            type="button"
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending}
          >
            {saveMutation.isPending ? "Saving..." : "Save Search Configuration"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => testMutation.mutate()}
            disabled={testMutation.isPending}
          >
            <PlugZap className="h-4 w-4" />
            {testMutation.isPending ? "Testing..." : "Test Search Connection"}
          </Button>
        </div>
      </Card>
    </div>
  );
}
