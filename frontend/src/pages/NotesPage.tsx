import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import {
  CheckCircle2,
  Columns2,
  History,
  Loader2,
  Plus,
  RotateCcw,
  Search,
  Sparkles,
  Star,
  Trash2,
  Upload,
} from "lucide-react";
import { enhancementApi, knowledgeApi, notesApi } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import { RichTextEditor } from "@/components/editor/RichTextEditor";
import { EnhancementCompareView } from "@/components/editor/EnhancementCompareView";
import { Button } from "@/components/ui/Button";
import { Badge, Card, Input } from "@/components/ui/Card";
import type { EnhancementOptions, Note } from "@/types";

export function NotesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();

  const filterParam = searchParams.get("filter");
  const selectedIdParam = searchParams.get("id");

  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState<"updated_at" | "created_at" | "title">(
    "updated_at"
  );
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [selectedNoteId, setSelectedNoteId] = useState<string | null>(
    selectedIdParam
  );

  // Local editor draft state
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [noteType, setNoteType] = useState("general");
  const [categoryId, setCategoryId] = useState<string>("");
  const [tagsText, setTagsText] = useState("");
  const [saveState, setSaveState] = useState<"saved" | "saving" | "dirty">(
    "saved"
  );
  const [showCompare, setShowCompare] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const [showEnhanceOptions, setShowEnhanceOptions] = useState(false);
  const [enhanceOptions, setEnhanceOptions] = useState<EnhancementOptions>({
    grammar: true,
    structure: true,
    concepts: true,
    summary: true,
    extract_tasks_entities: true,
    generate_flashcards: false,
    web_research: false,
  });
  const [streamingNode, setStreamingNode] = useState<string | null>(null);
  const [enhanceError, setEnhanceError] = useState<string | null>(null);
  const [semanticMode, setSemanticMode] = useState(false);
  const setActiveEnhancement = useAppStore((s) => s.setActiveEnhancement);
  const setRelatedNotes = useAppStore((s) => s.setRelatedNotes);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const favoriteOnly = filterParam === "favorites";

  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: notesApi.categories,
  });

  const { data: notesData, isLoading } = useQuery({
    queryKey: ["notes", search, selectedCategory, favoriteOnly, sortBy],
    queryFn: () =>
      notesApi.list({
        search: search || undefined,
        category_id: selectedCategory || undefined,
        favorite_only: favoriteOnly,
        sort_by: sortBy,
      }),
  });

  const notes = notesData?.items ?? [];

  const activeNote: Note | undefined = useMemo(
    () => notes.find((n) => n.id === selectedNoteId) ?? notes[0],
    [notes, selectedNoteId]
  );

  useEffect(() => {
    if (selectedIdParam) {
      setSelectedNoteId(selectedIdParam);
    }
  }, [selectedIdParam]);

  useEffect(() => {
    if (activeNote) {
      setSelectedNoteId(activeNote.id);
      setTitle(activeNote.title);
      setContent(activeNote.current_content);
      setNoteType(activeNote.note_type);
      setCategoryId(activeNote.category_id || "");
      setTagsText(activeNote.tags.map((t) => t.name).join(", "));
      setSaveState("saved");
    }
  }, [activeNote?.id]);

  const { data: versions = [] } = useQuery({
    queryKey: ["note-versions", activeNote?.id],
    queryFn: () => notesApi.versions(activeNote!.id),
    enabled: Boolean(activeNote?.id && showVersions),
  });

  const { data: enhancementStatus, refetch: refetchEnhancement } = useQuery({
    queryKey: ["note-enhancement", activeNote?.id],
    queryFn: () => enhancementApi.getStatus(activeNote!.id),
    enabled: Boolean(activeNote?.id),
  });

  const { data: relatedData = [] } = useQuery({
    queryKey: ["note-related", activeNote?.id],
    queryFn: () => knowledgeApi.related(activeNote!.id),
    enabled: Boolean(activeNote?.id),
  });

  const { data: semanticSearchData } = useQuery({
    queryKey: ["semantic-search", search],
    queryFn: () => knowledgeApi.search(search, 20),
    enabled: Boolean(semanticMode && search.trim().length > 1),
  });

  useEffect(() => {
    setActiveEnhancement(enhancementStatus ?? null);
  }, [enhancementStatus, setActiveEnhancement]);

  useEffect(() => {
    setRelatedNotes(relatedData);
  }, [relatedData, setRelatedNotes]);

  const handleEnhance = async () => {
    if (!activeNote) return;
    setEnhanceError(null);
    setStreamingNode("starting");
    try {
      // Save latest editor changes before invoking agent workflow
      if (saveState === "dirty") {
        await notesApi.update(activeNote.id, {
          title,
          content,
          note_type: noteType,
          category_id: categoryId || null,
          tags: tagsText
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        });
        setSaveState("saved");
      }

      await enhancementApi.enhanceStream(activeNote.id, enhanceOptions, (evt) => {
        if (evt.type === "node_update" && evt.node) {
          setStreamingNode(evt.node);
        } else if (evt.type === "completed") {
          setStreamingNode(null);
        } else if (evt.type === "error") {
          setEnhanceError(evt.message || "Enhancement failed");
          setStreamingNode(null);
        }
      });
      await refetchEnhancement();
      queryClient.invalidateQueries({ queryKey: ["notes"] });
    } catch (err) {
      setEnhanceError(
        err instanceof Error ? err.message : "Enhancement failed"
      );
      setStreamingNode(null);
    }
  };

  const approveMutation = useMutation({
    mutationFn: (payload: {
      mode: "accept_all" | "accept_selected" | "custom_edit";
      custom_content?: string;
      apply_entities: boolean;
      apply_tasks: boolean;
      apply_flashcards: boolean;
    }) => enhancementApi.approve(activeNote!.id, payload),
    onSuccess: (updated) => {
      setContent(updated.current_content);
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["note-versions"] });
      queryClient.invalidateQueries({ queryKey: ["note-enhancement"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () => enhancementApi.reject(activeNote!.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["note-enhancement"] });
    },
  });

  const createMutation = useMutation({
    mutationFn: () =>
      notesApi.create({
        title: "Untitled Note",
        content: "<p></p>",
        note_type: "general",
      }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setSelectedNoteId(created.id);
      setSearchParams({ id: created.id });
    },
  });

  const importMutation = useMutation({
    mutationFn: (file: File) => notesApi.importDocument(file),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setSelectedNoteId(created.id);
      setSearchParams({ id: created.id });
    },
    onError: (err) => {
      setEnhanceError(
        err instanceof Error ? err.message : "Document import failed"
      );
    },
  });

  const updateMutation = useMutation({
    mutationFn: (payload: {
      id: string;
      save_version?: boolean;
      is_favorite?: boolean;
    }) =>
      notesApi.update(payload.id, {
        title,
        content,
        note_type: noteType,
        category_id: categoryId || null,
        tags: tagsText
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        is_favorite: payload.is_favorite,
        save_version: payload.save_version,
      }),
    onMutate: () => setSaveState("saving"),
    onSuccess: () => {
      setSaveState("saved");
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["note-versions"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notesApi.delete(id),
    onSuccess: () => {
      setSelectedNoteId(null);
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const restoreMutation = useMutation({
    mutationFn: ({ noteId, versionId }: { noteId: string; versionId: string }) =>
      notesApi.restoreVersion(noteId, versionId),
    onSuccess: (restored) => {
      setTitle(restored.title);
      setContent(restored.current_content);
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["note-versions"] });
    },
  });

  // Debounced auto-save
  useEffect(() => {
    if (!activeNote || saveState !== "dirty") return;
    const timer = setTimeout(() => {
      updateMutation.mutate({ id: activeNote.id, save_version: false });
    }, 900);
    return () => clearTimeout(timer);
  }, [title, content, noteType, categoryId, tagsText, saveState, activeNote?.id]);

  return (
    <div className="grid h-full gap-5 lg:grid-cols-12">
      {/* Notes List Column */}
      <Card className="flex flex-col lg:col-span-4 overflow-hidden">
        <div className="border-b border-border p-3.5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h1 className="text-base font-semibold">
              {favoriteOnly ? "Favorite Notes" : "All Notes"}
            </h1>
            <div className="flex items-center gap-1.5">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) importMutation.mutate(f);
                  e.target.value = "";
                }}
              />
              <Button
                size="sm"
                variant="outline"
                title="Import PDF, DOCX, TXT, or Markdown"
                onClick={() => fileInputRef.current?.click()}
                disabled={importMutation.isPending}
              >
                <Upload className="h-3.5 w-3.5" />
                Import
              </Button>
              <Button
                size="sm"
                onClick={() => createMutation.mutate()}
                disabled={createMutation.isPending}
              >
                <Plus className="h-3.5 w-3.5" />
                New Note
              </Button>
            </div>
          </div>

          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              className="pl-8 pr-24"
              placeholder={
                semanticMode
                  ? "Ask natural language query..."
                  : "Search notes..."
              }
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button
              type="button"
              onClick={() => setSemanticMode((v) => !v)}
              className={`absolute right-1.5 top-1.5 rounded px-2 py-1 text-[10px] font-semibold transition ${
                semanticMode
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted text-muted-foreground hover:text-foreground"
              }`}
              title="Toggle semantic vector + full-text search"
            >
              {semanticMode ? "Semantic AI" : "Keyword"}
            </button>
          </div>

          <div className="flex gap-2">
            <select
              aria-label="Filter by category"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="h-8 flex-1 rounded-md border border-input bg-background px-2 text-xs"
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Sort notes"
              value={sortBy}
              onChange={(e) =>
                setSortBy(e.target.value as "updated_at" | "created_at" | "title")
              }
              className="h-8 rounded-md border border-input bg-background px-2 text-xs"
            >
              <option value="updated_at">Recent</option>
              <option value="created_at">Created</option>
              <option value="title">Title</option>
            </select>
          </div>
        </div>

        <div className="flex-1 divide-y divide-border overflow-y-auto">
          {semanticMode && search.trim().length > 1 ? (
            semanticSearchData?.results?.length ? (
              semanticSearchData.results.map((hit) => (
                <button
                  key={hit.note_id}
                  type="button"
                  onClick={() => {
                    setSelectedNoteId(hit.note_id);
                    setSearchParams({ id: hit.note_id });
                  }}
                  className={`w-full p-3.5 text-left transition hover:bg-muted/60 ${
                    activeNote?.id === hit.note_id ? "bg-accent/70" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium line-clamp-1">
                      {hit.title}
                    </p>
                    <Badge className="text-[10px] py-0">
                      {Math.round(hit.combined_score * 100)}%
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground line-clamp-2">
                    {hit.snippet}
                  </p>
                </button>
              ))
            ) : (
              <p className="p-4 text-xs text-muted-foreground">
                No semantic matches found.
              </p>
            )
          ) : isLoading ? (
            <p className="p-4 text-xs text-muted-foreground">Loading notes...</p>
          ) : notes.length === 0 ? (
            <p className="p-4 text-xs text-muted-foreground">
              No matching notes found.
            </p>
          ) : (
            notes.map((n) => (
              <button
                key={n.id}
                type="button"
                onClick={() => {
                  setSelectedNoteId(n.id);
                  setSearchParams({ id: n.id });
                }}
                className={`w-full p-3.5 text-left transition hover:bg-muted/60 ${
                  activeNote?.id === n.id ? "bg-accent/70" : ""
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-medium line-clamp-1">{n.title}</p>
                  {n.is_favorite && (
                    <Star className="h-3.5 w-3.5 shrink-0 fill-amber-400 text-amber-400" />
                  )}
                </div>
                <p className="mt-1 text-xs text-muted-foreground line-clamp-2">
                  {n.current_content.replace(/<[^>]+>/g, " ").trim() ||
                    "Empty note"}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <Badge className="text-[10px] py-0">{n.note_type}</Badge>
                  {n.tags.slice(0, 2).map((t) => (
                    <span
                      key={t.id}
                      className="text-[10px] text-muted-foreground"
                    >
                      #{t.name}
                    </span>
                  ))}
                </div>
              </button>
            ))
          )}
        </div>
      </Card>

      {/* Editor Column */}
      <div className="flex flex-col gap-4 lg:col-span-8">
        {activeNote ? (
          <>
            <Card className="p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <input
                  value={title}
                  onChange={(e) => {
                    setTitle(e.target.value);
                    setSaveState("dirty");
                  }}
                  placeholder="Note Title"
                  className="min-w-0 flex-1 bg-transparent text-xl font-bold tracking-tight focus:outline-none"
                />

                <div className="flex items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 text-xs text-muted-foreground mr-1">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                    {saveState === "saving"
                      ? "Saving..."
                      : saveState === "dirty"
                        ? "Unsaved"
                        : "Saved"}
                  </span>

                  <Button
                    size="sm"
                    onClick={handleEnhance}
                    disabled={Boolean(streamingNode)}
                  >
                    {streamingNode ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Sparkles className="h-3.5 w-3.5" />
                    )}
                    {streamingNode
                      ? `Agent: ${streamingNode}`
                      : "Enhance with AI"}
                  </Button>

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setShowEnhanceOptions((v) => !v)}
                  >
                    Options
                  </Button>

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      updateMutation.mutate({
                        id: activeNote.id,
                        save_version: true,
                      })
                    }
                  >
                    Save Snapshot
                  </Button>

                  <Button
                    variant={showCompare ? "secondary" : "outline"}
                    size="sm"
                    onClick={() => setShowCompare((v) => !v)}
                    title="Compare original vs current"
                  >
                    <Columns2 className="h-3.5 w-3.5" />
                    Compare
                  </Button>

                  <Button
                    variant={showVersions ? "secondary" : "outline"}
                    size="sm"
                    onClick={() => setShowVersions((v) => !v)}
                    title="Version history"
                  >
                    <History className="h-3.5 w-3.5" />
                  </Button>

                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Toggle favorite"
                    onClick={() =>
                      updateMutation.mutate({
                        id: activeNote.id,
                        is_favorite: !activeNote.is_favorite,
                      })
                    }
                  >
                    <Star
                      className={`h-4 w-4 ${
                        activeNote.is_favorite
                          ? "fill-amber-400 text-amber-400"
                          : ""
                      }`}
                    />
                  </Button>

                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Delete note"
                    onClick={() => deleteMutation.mutate(activeNote.id)}
                  >
                    <Trash2 className="h-4 w-4 text-red-500" />
                  </Button>
                </div>
              </div>

              <div className="grid gap-2 sm:grid-cols-3">
                <select
                  aria-label="Note type"
                  value={noteType}
                  onChange={(e) => {
                    setNoteType(e.target.value);
                    setSaveState("dirty");
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  {[
                    "general",
                    "lecture",
                    "technical",
                    "research",
                    "meeting",
                    "project",
                    "study",
                    "personal",
                  ].map((type) => (
                    <option key={type} value={type}>
                      Type: {type}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Note category"
                  value={categoryId}
                  onChange={(e) => {
                    setCategoryId(e.target.value);
                    setSaveState("dirty");
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="">No Category</option>
                  {categories.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.name}
                    </option>
                  ))}
                </select>

                <Input
                  className="h-8 text-xs"
                  placeholder="Tags (comma-separated)"
                  value={tagsText}
                  onChange={(e) => {
                    setTagsText(e.target.value);
                    setSaveState("dirty");
                  }}
                />
              </div>

              {showEnhanceOptions && (
                <div className="flex flex-wrap gap-4 rounded-lg border border-border bg-muted/40 p-3 text-xs">
                  {(
                    [
                      ["grammar", "Grammar & Clarity"],
                      ["structure", "Structure & Headings"],
                      ["concepts", "Concept Explanations"],
                      ["extract_tasks_entities", "Tasks & Entities"],
                      ["generate_flashcards", "Flashcards"],
                      ["web_research", "Web Research"],
                    ] as const
                  ).map(([key, label]) => (
                    <label
                      key={key}
                      className="inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={enhanceOptions[key]}
                        onChange={(e) =>
                          setEnhanceOptions((prev) => ({
                            ...prev,
                            [key]: e.target.checked,
                          }))
                        }
                      />
                      {label}
                    </label>
                  ))}
                </div>
              )}

              {enhanceError && (
                <div className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300">
                  {enhanceError}
                </div>
              )}
            </Card>

            {enhancementStatus?.status === "awaiting_approval" &&
              enhancementStatus.enhanced_content && (
                <EnhancementCompareView
                  originalContent={activeNote.original_content}
                  enhancement={enhancementStatus}
                  onApprove={(payload) => approveMutation.mutate(payload)}
                  onReject={() => rejectMutation.mutate()}
                  isSubmitting={
                    approveMutation.isPending || rejectMutation.isPending
                  }
                />
              )}

            {showCompare ? (
              <div className="grid gap-4 md:grid-cols-2">
                <Card className="p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase text-muted-foreground">
                      Preserved Original Content
                    </span>
                    <Badge>Immutable</Badge>
                  </div>
                  <div
                    className="prose prose-sm max-w-none text-sm text-muted-foreground"
                    dangerouslySetInnerHTML={{
                      __html: activeNote.original_content || "<p>(Empty)</p>",
                    }}
                  />
                </Card>
                <div className="space-y-2">
                  <RichTextEditor
                    content={content}
                    onChange={(html) => {
                      setContent(html);
                      setSaveState("dirty");
                    }}
                  />
                </div>
              </div>
            ) : (
              <RichTextEditor
                content={content}
                onChange={(html) => {
                  setContent(html);
                  setSaveState("dirty");
                }}
              />
            )}

            {showVersions && (
              <Card className="p-4 space-y-3">
                <h2 className="text-sm font-semibold">Version History</h2>
                <div className="space-y-2">
                  {versions.map((v) => (
                    <div
                      key={v.id}
                      className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-semibold">
                          v{v.version_number} ({v.version_type})
                        </span>
                        <span className="ml-2 text-muted-foreground">
                          {v.summary || v.title}
                        </span>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          restoreMutation.mutate({
                            noteId: activeNote.id,
                            versionId: v.id,
                          })
                        }
                      >
                        <RotateCcw className="h-3 w-3" />
                        Restore
                      </Button>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </>
        ) : (
          <Card className="flex flex-1 flex-col items-center justify-center p-12 text-center space-y-3">
            <p className="text-base font-semibold">No note selected</p>
            <p className="text-sm text-muted-foreground">
              Select a note from the list or create a new one to begin editing.
            </p>
            <Button onClick={() => createMutation.mutate()}>
              <Plus className="h-4 w-4" />
              Create First Note
            </Button>
          </Card>
        )}
      </div>
    </div>
  );
}
