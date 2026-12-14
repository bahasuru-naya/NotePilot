import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Cpu,
  KeyRound,
  PlugZap,
  ShieldCheck,
  Star,
  Trash2,
  XCircle,
} from "lucide-react";
import { providersApi } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";
import type { ConnectionTestResult, LLMProviderSummary } from "@/types";

const FALLBACK_PROVIDERS: LLMProviderSummary[] = [
  {
    provider_name: "groq",
    display_name: "Groq",
    requires_api_key: true,
    supports_base_url: false,
    selected_model: "openai/gpt-oss-120b",
    base_url: null,
    temperature: 0.3,
    max_tokens: 2048,
    is_default: true,
    is_enabled: true,
    has_api_key: false,
    masked_api_key: null,
    last_test_status: "untested",
    last_tested_at: null,
    available_models: [
      {
        id: "openai/gpt-oss-120b",
        display_name: "OpenAI GPT-OSS 120B",
        capabilities: {
          supports_tool_calling: true,
          supports_structured_output: true,
          supports_streaming: true,
          supports_vision: false,
          max_context_tokens: 131072,
        },
      },
    ],
  },
];

export function AIProvidersSettings() {
  const queryClient = useQueryClient();
  const { user, setUser } = useAppStore();

  const { data: providers = FALLBACK_PROVIDERS } = useQuery({
    queryKey: ["llm-providers"],
    queryFn: providersApi.list,
  });

  const [selectedName, setSelectedName] = useState<string>("groq");
  const activeProvider = useMemo(
    () =>
      providers.find((p) => p.provider_name === selectedName) ??
      providers.find((p) => p.is_default) ??
      providers[0],
    [providers, selectedName]
  );

  const [apiKeyInput, setApiKeyInput] = useState("");
  const [selectedModel, setSelectedModel] = useState(
    activeProvider.selected_model
  );
  const [baseUrl, setBaseUrl] = useState(
    activeProvider.base_url || "http://localhost:11434"
  );
  const [temperature, setTemperature] = useState(activeProvider.temperature);
  const [maxTokens, setMaxTokens] = useState(activeProvider.max_tokens);
  const [discoveredByProvider, setDiscoveredByProvider] = useState<
    Record<string, string[]>
  >({});
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    if (activeProvider) {
      setSelectedModel(activeProvider.selected_model);
      setBaseUrl(activeProvider.base_url || "http://localhost:11434");
      setTemperature(activeProvider.temperature);
      setMaxTokens(activeProvider.max_tokens);
      setApiKeyInput("");
    }
  }, [activeProvider.provider_name]);

  const mergedModelOptions = useMemo(() => {
    const live = discoveredByProvider[activeProvider.provider_name] || [];
    const base = activeProvider.available_models.map((m) => ({
      id: m.id,
      label: `${m.display_name} (${m.id})`,
    }));
    const seen = new Set(base.map((b) => b.id));
    for (const id of live) {
      if (!seen.has(id)) {
        seen.add(id);
        base.push({ id, label: `${id} (Live)` });
      }
    }
    if (selectedModel && !seen.has(selectedModel)) {
      base.unshift({ id: selectedModel, label: `${selectedModel} (Current)` });
    }
    return base;
  }, [activeProvider, discoveredByProvider, selectedModel]);

  const selectedModelMeta = useMemo(
    () =>
      activeProvider.available_models.find((m) => m.id === selectedModel) ??
      activeProvider.available_models[0],
    [activeProvider, selectedModel]
  );

  const syncUserDefault = (providerName: string) => {
    if (user?.settings) {
      setUser({
        ...user,
        settings: { ...user.settings, default_llm_provider: providerName },
      });
    }
  };

  const saveMutation = useMutation({
    mutationFn: () =>
      providersApi.save({
        provider_name: activeProvider.provider_name,
        selected_model: selectedModel,
        api_key: apiKeyInput.trim() || undefined,
        base_url: activeProvider.supports_base_url ? baseUrl.trim() : null,
        temperature: Number(temperature),
        max_tokens: Number(maxTokens),
      }),
    onSuccess: (updated) => {
      setApiKeyInput("");
      setFeedback({
        type: "success",
        text: `${updated.display_name} configuration encrypted and saved.`,
      });
      queryClient.invalidateQueries({ queryKey: ["llm-providers"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to save configuration.",
      });
    },
  });

  const testMutation = useMutation({
    mutationFn: () =>
      providersApi.test(activeProvider.provider_name, {
        api_key: apiKeyInput.trim() || undefined,
        model: selectedModel,
        base_url: activeProvider.supports_base_url ? baseUrl.trim() : undefined,
      }),
    onSuccess: (result: ConnectionTestResult) => {
      let extraMsg = "";
      if (result.success && result.discovered_models?.length > 0) {
        setDiscoveredByProvider((prev) => ({
          ...prev,
          [activeProvider.provider_name]: result.discovered_models,
        }));
        if (!result.discovered_models.includes(selectedModel)) {
          const suggested = result.discovered_models[0];
          setSelectedModel(suggested);
          extraMsg = ` Loaded ${result.discovered_models.length} live models and selected '${suggested}' (click Save Configuration to apply).`;
        } else {
          extraMsg = ` Loaded ${result.discovered_models.length} live models.`;
        }
      }
      setFeedback({
        type: result.success ? "success" : "error",
        text: result.success
          ? `${result.message} (${result.latency_ms} ms)${extraMsg}`
          : result.message,
      });
      queryClient.invalidateQueries({ queryKey: ["llm-providers"] });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Connection test failed.",
      });
    },
  });

  const setDefaultMutation = useMutation({
    mutationFn: () =>
      providersApi.setDefault({
        provider_name: activeProvider.provider_name,
        selected_model: selectedModel,
      }),
    onSuccess: (updated) => {
      syncUserDefault(updated.provider_name);
      setFeedback({
        type: "success",
        text: `${updated.display_name} (${updated.selected_model}) is now your active default provider.`,
      });
      queryClient.invalidateQueries({ queryKey: ["llm-providers"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to switch default provider.",
      });
    },
  });

  const deleteCredMutation = useMutation({
    mutationFn: () => providersApi.deleteCredentials(activeProvider.provider_name),
    onSuccess: () => {
      setApiKeyInput("");
      setFeedback({
        type: "success",
        text: `Removed stored encrypted credentials for ${activeProvider.display_name}.`,
      });
      queryClient.invalidateQueries({ queryKey: ["llm-providers"] });
    },
  });

  const renderStatusBadge = (status: string) => {
    if (status === "connected") {
      return (
        <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
          <CheckCircle2 className="mr-1 h-3 w-3" />
          Connected
        </Badge>
      );
    }
    if (status === "failed") {
      return (
        <Badge className="border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-400">
          <XCircle className="mr-1 h-3 w-3" />
          Connection Failed
        </Badge>
      );
    }
    return <Badge>Untested</Badge>;
  };

  return (
    <div className="space-y-6">
      {/* Provider Selector Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {providers.map((p) => {
          const active = p.provider_name === activeProvider.provider_name;
          return (
            <button
              key={p.provider_name}
              type="button"
              onClick={() => {
                setSelectedName(p.provider_name);
                setFeedback(null);
              }}
              className={`rounded-xl border p-3.5 text-left transition ${
                active
                  ? "border-primary bg-accent/60 shadow-sm"
                  : "border-border bg-card hover:border-primary/40"
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="text-sm font-semibold">{p.display_name}</span>
                {p.is_default && (
                  <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                )}
              </div>
              <p className="mt-1 text-[11px] text-muted-foreground truncate">
                {p.selected_model}
              </p>
              <div className="mt-2 flex items-center gap-1.5 text-[11px]">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    p.last_test_status === "connected"
                      ? "bg-emerald-500"
                      : p.has_api_key || !p.requires_api_key
                        ? "bg-amber-400"
                        : "bg-slate-400"
                  }`}
                />
                <span className="text-muted-foreground">
                  {p.is_default
                    ? "Default"
                    : p.has_api_key
                      ? "Key Saved"
                      : p.requires_api_key
                        ? "Not Configured"
                        : "Local"}
                </span>
              </div>
            </button>
          );
        })}
      </div>

      {/* Selected Provider Configuration Form */}
      <Card className="p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-primary" />
              <h2 className="text-lg font-semibold">
                Provider: {activeProvider.display_name}
              </h2>
              {activeProvider.is_default && (
                <Badge className="bg-primary/10 text-primary border-primary/20">
                  Active Default
                </Badge>
              )}
            </div>
            <p className="text-xs text-muted-foreground">
              Credentials are encrypted server-side with AES-256-GCM and never
              stored in browser storage.
            </p>
          </div>
          {renderStatusBadge(activeProvider.last_test_status)}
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
          {activeProvider.requires_api_key ? (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="provider-api-key"
                  className="text-xs font-medium flex items-center gap-1.5"
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  API Key
                </label>
                {activeProvider.has_api_key && activeProvider.masked_api_key && (
                  <span className="text-[11px] font-mono text-muted-foreground">
                    Saved: {activeProvider.masked_api_key}
                  </span>
                )}
              </div>
              <div className="flex gap-2">
                <Input
                  id="provider-api-key"
                  type="password"
                  autoComplete="new-password"
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder={
                    activeProvider.has_api_key
                      ? "Enter new key to replace saved key"
                      : `Enter ${activeProvider.display_name} API key`
                  }
                />
                {activeProvider.has_api_key && (
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    title="Remove saved API key"
                    aria-label="Remove saved API key"
                    onClick={() => deleteCredMutation.mutate()}
                  >
                    <Trash2 className="h-4 w-4 text-red-500" />
                  </Button>
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-1.5">
              <label htmlFor="ollama-base-url" className="text-xs font-medium">
                Ollama Base URL
              </label>
              <Input
                id="ollama-base-url"
                type="url"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="http://localhost:11434"
              />
            </div>
          )}

          <div className="space-y-1.5">
            <label htmlFor="provider-model" className="text-xs font-medium">
              Model (select from list or type custom model name)
            </label>
            <div className="space-y-2">
              <select
                id="provider-model"
                value={
                  mergedModelOptions.some((m) => m.id === selectedModel)
                    ? selectedModel
                    : "__custom__"
                }
                onChange={(e) => {
                  if (e.target.value !== "__custom__") {
                    setSelectedModel(e.target.value);
                  }
                }}
                className="flex h-9 w-full rounded-lg border border-input bg-background px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {mergedModelOptions.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
                <option value="__custom__">Custom model ID (enter below)</option>
              </select>
              <Input
                aria-label="Enter model name"
                className="font-mono text-xs"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                placeholder="Or enter exact model name (e.g. qwen/qwen3.8-27b)"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="provider-temp" className="text-xs font-medium">
              Temperature ({temperature})
            </label>
            <Input
              id="provider-temp"
              type="number"
              step="0.1"
              min="0"
              max="2"
              value={temperature}
              onChange={(e) => setTemperature(Number(e.target.value))}
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="provider-max-tokens" className="text-xs font-medium">
              Maximum Output Tokens
            </label>
            <Input
              id="provider-max-tokens"
              type="number"
              step="128"
              min="64"
              max="128000"
              value={maxTokens}
              onChange={(e) => setMaxTokens(Number(e.target.value))}
            />
          </div>
        </div>

        {/* Model Capabilities Check */}
        {selectedModelMeta && (
          <div className="rounded-lg border border-border bg-muted/40 p-3.5 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <ShieldCheck className="h-3.5 w-3.5 text-primary" />
              Model Capabilities ({selectedModel})
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge>
                Tool Calling:{" "}
                {selectedModelMeta.capabilities.supports_tool_calling
                  ? "Supported"
                  : "Fallback"}
              </Badge>
              <Badge>
                Structured Output:{" "}
                {selectedModelMeta.capabilities.supports_structured_output
                  ? "Native"
                  : "Prompt-Validated"}
              </Badge>
              <Badge>
                Streaming:{" "}
                {selectedModelMeta.capabilities.supports_streaming ? "Yes" : "No"}
              </Badge>
              <Badge>
                Context:{" "}
                {selectedModelMeta.capabilities.max_context_tokens.toLocaleString()}{" "}
                tokens
              </Badge>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2.5 pt-2">
          <Button
            type="button"
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending}
          >
            {saveMutation.isPending ? "Saving..." : "Save Configuration"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => testMutation.mutate()}
            disabled={testMutation.isPending}
          >
            <PlugZap className="h-4 w-4" />
            {testMutation.isPending ? "Testing..." : "Test Connection"}
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={() => setDefaultMutation.mutate()}
            disabled={setDefaultMutation.isPending || activeProvider.is_default}
          >
            <Star className="h-4 w-4" />
            {activeProvider.is_default ? "Default Provider" : "Set as Default"}
          </Button>
        </div>
      </Card>
    </div>
  );
}
