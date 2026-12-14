import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Bot,
  FileText,
  Globe,
  MessageSquarePlus,
  Send,
  Trash2,
} from "lucide-react";
import { chatApi } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";
import type { ChatCitation } from "@/types";

export function AssistantPage() {
  const queryClient = useQueryClient();
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [useWebSearch, setUseWebSearch] = useState(false);
  const [streamingReply, setStreamingReply] = useState<string | null>(null);
  const [streamingCitations, setStreamingCitations] = useState<ChatCitation[]>(
    []
  );
  const [streamingTools, setStreamingTools] = useState<Record<string, unknown>[]>(
    []
  );
  const [error, setError] = useState<string | null>(null);

  const { data: threads = [] } = useQuery({
    queryKey: ["chat-threads"],
    queryFn: chatApi.threads,
  });

  const { data: messages = [] } = useQuery({
    queryKey: ["chat-messages", activeThreadId],
    queryFn: () => chatApi.messages(activeThreadId!),
    enabled: Boolean(activeThreadId),
  });

  const deleteThreadMutation = useMutation({
    mutationFn: chatApi.deleteThread,
    onSuccess: (_, id) => {
      if (activeThreadId === id) setActiveThreadId(null);
      queryClient.invalidateQueries({ queryKey: ["chat-threads"] });
    },
  });

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || streamingReply !== null) return;
    const messageText = input.trim();
    setInput("");
    setError(null);
    setStreamingReply("");
    setStreamingCitations([]);
    setStreamingTools([]);

    try {
      let acc = "";
      await chatApi.stream(
        {
          message: messageText,
          thread_id: activeThreadId,
          use_web_search: useWebSearch,
        },
        (evt) => {
          if (evt.type === "tools") {
            if (evt.thread_id) setActiveThreadId(evt.thread_id);
            setStreamingTools(evt.tool_calls || []);
            setStreamingCitations((evt.citations || []) as ChatCitation[]);
          } else if (evt.type === "token" && evt.content) {
            acc += evt.content;
            setStreamingReply(acc);
          } else if (evt.type === "error") {
            setError(evt.message || "Chat failed");
            setStreamingReply(null);
            queryClient.invalidateQueries({ queryKey: ["chat-threads"] });
          } else if (evt.type === "completed") {
            setStreamingReply(null);
            queryClient.invalidateQueries({ queryKey: ["chat-threads"] });
            if (evt.thread?.id) {
              setActiveThreadId(evt.thread.id);
              queryClient.invalidateQueries({
                queryKey: ["chat-messages", evt.thread.id],
              });
            }
          }
        }
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat failed");
      setStreamingReply(null);
    }
  };

  return (
    <div className="grid h-full gap-5 lg:grid-cols-12">
      {/* Threads Sidebar */}
      <Card className="flex flex-col lg:col-span-3 overflow-hidden">
        <div className="flex items-center justify-between border-b border-border p-3.5">
          <h2 className="text-sm font-semibold">Conversations</h2>
          <Button
            size="sm"
            variant="outline"
            onClick={() => setActiveThreadId(null)}
          >
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New
          </Button>
        </div>
        <div className="flex-1 divide-y divide-border overflow-y-auto">
          {threads.length === 0 ? (
            <p className="p-4 text-xs text-muted-foreground">
              No conversations yet.
            </p>
          ) : (
            threads.map((t) => (
              <div
                key={t.id}
                className={`flex items-center justify-between gap-2 p-3 text-xs ${
                  activeThreadId === t.id ? "bg-accent/70" : "hover:bg-muted/50"
                }`}
              >
                <button
                  type="button"
                  onClick={() => setActiveThreadId(t.id)}
                  className="flex-1 text-left font-medium line-clamp-1"
                >
                  {t.title}
                </button>
                <button
                  type="button"
                  onClick={() => deleteThreadMutation.mutate(t.id)}
                  aria-label="Delete thread"
                  className="text-muted-foreground hover:text-red-500"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </Card>

      {/* Chat Workspace */}
      <Card className="flex flex-col lg:col-span-9 overflow-hidden">
        <div className="flex items-center justify-between border-b border-border px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-primary" />
            <h1 className="text-base font-semibold">
              Personal Knowledge AI Assistant
            </h1>
          </div>
          <label className="inline-flex items-center gap-2 text-xs cursor-pointer">
            <input
              type="checkbox"
              checked={useWebSearch}
              onChange={(e) => setUseWebSearch(e.target.checked)}
            />
            Include Web Search when needed
          </label>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 && streamingReply === null && (
            <div className="rounded-xl border border-dashed border-border p-6 text-center text-sm text-muted-foreground space-y-2">
              <p className="font-medium text-foreground">
                Ask anything about your personal notes
              </p>
              <p className="text-xs">
                Try: "What did I write about reinforcement learning?" or "Compare
                my notes on supervised and unsupervised learning."
              </p>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-xl p-4 text-sm space-y-2 ${
                m.role === "user"
                  ? "ml-auto max-w-2xl bg-primary text-primary-foreground"
                  : "mr-auto max-w-3xl border border-border bg-muted/40"
              }`}
            >
              <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>

              {m.role === "assistant" && m.citations?.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-2 border-t border-border/60">
                  {m.citations.map((c, idx) =>
                    c.source_type === "personal_note" && c.note_id ? (
                      <Link
                        key={idx}
                        to={`/notes?id=${c.note_id}`}
                        className="inline-flex items-center gap-1 rounded-full border border-border bg-background px-2.5 py-0.5 text-[11px] font-medium hover:border-primary"
                      >
                        <FileText className="h-3 w-3 text-primary" />
                        Note: {c.title}
                      </Link>
                    ) : c.url ? (
                      <a
                        key={idx}
                        href={c.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-full border border-border bg-background px-2.5 py-0.5 text-[11px] font-medium text-primary hover:underline"
                      >
                        <Globe className="h-3 w-3" />
                        Web: {c.title}
                      </a>
                    ) : null
                  )}
                </div>
              )}
            </div>
          ))}

          {streamingReply !== null && (
            <div className="mr-auto max-w-3xl rounded-xl border border-primary/30 bg-muted/40 p-4 text-sm space-y-2">
              {streamingTools.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {streamingTools.map((tc, i) => (
                    <Badge key={i}>{String(tc.tool || "tool")}</Badge>
                  ))}
                </div>
              )}
              <p className="whitespace-pre-wrap leading-relaxed">
                {streamingReply || "Searching knowledge base..."}
              </p>
              {streamingCitations.length > 0 && (
                <p className="text-[11px] text-muted-foreground">
                  Using {streamingCitations.length} retrieved source(s)
                </p>
              )}
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </div>
          )}
        </div>

        <form
          onSubmit={handleSend}
          className="flex gap-2 border-t border-border p-4"
        >
          <Input
            placeholder="Ask a question across your personal knowledge base..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <Button type="submit" disabled={streamingReply !== null}>
            <Send className="h-4 w-4" />
            Send
          </Button>
        </form>
      </Card>
    </div>
  );
}
