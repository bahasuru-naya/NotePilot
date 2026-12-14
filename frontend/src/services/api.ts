import { useAppStore } from "@/stores/useAppStore";
import type {
  AuthTokenResponse,
  Category,
  ChatMessageItem,
  ChatThreadItem,
  ConnectionTestResult,
  DashboardSummary,
  EmbeddingProviderSummary,
  EnhancementOptions,
  EnhancementStatus,
  FlashcardItem,
  GraphEdgeItem,
  KnowledgeGraphResponse,
  KnowledgeSearchResponse,
  LLMProviderSummary,
  Note,
  NoteListResponse,
  NoteVersion,
  QuizQuestionItem,
  RelatedNoteItem,
  SearchConnectionResult,
  SearchProviderSummary,
  TaskItem,
  User,
} from "@/types";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = useAppStore.getState().token;
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401) {
      useAppStore.getState().clearAuth();
    }
    throw new ApiError(
      res.status,
      data?.detail || `Request failed with status ${res.status}`
    );
  }
  return data as T;
}

export const authApi = {
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
  }) =>
    request<AuthTokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<AuthTokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => request<User>("/auth/me"),

  logout: () => request<{ message: string }>("/auth/logout", { method: "POST" }),
};

export const notesApi = {
  list: (params: {
    search?: string;
    category_id?: string;
    favorite_only?: boolean;
    sort_by?: string;
  } = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.category_id) query.set("category_id", params.category_id);
    if (params.favorite_only) query.set("favorite_only", "true");
    if (params.sort_by) query.set("sort_by", params.sort_by);
    const qs = query.toString();
    return request<NoteListResponse>(`/notes${qs ? `?${qs}` : ""}`);
  },

  get: (id: string) => request<Note>(`/notes/${id}`),

  create: (payload: {
    title: string;
    content: string;
    note_type?: string;
    category_id?: string | null;
    tags?: string[];
    is_favorite?: boolean;
  }) =>
    request<Note>("/notes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  update: (
    id: string,
    payload: {
      title?: string;
      content?: string;
      note_type?: string;
      category_id?: string | null;
      tags?: string[];
      is_favorite?: boolean;
      save_version?: boolean;
    }
  ) =>
    request<Note>(`/notes/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  delete: (id: string) =>
    request<void>(`/notes/${id}`, {
      method: "DELETE",
    }),

  versions: (id: string) => request<NoteVersion[]>(`/notes/${id}/versions`),

  restoreVersion: (noteId: string, versionId: string) =>
    request<Note>(`/notes/${noteId}/versions/${versionId}/restore`, {
      method: "POST",
    }),

  categories: () => request<Category[]>("/notes/categories"),

  dashboardSummary: () => request<DashboardSummary>("/notes/dashboard/summary"),

  importDocument: async (file: File): Promise<Note> => {
    const token = useAppStore.getState().token;
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/notes/import`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ApiError(res.status, data?.detail || "Document import failed");
    }
    return data as Note;
  },
};

export const providersApi = {
  list: () => request<LLMProviderSummary[]>("/settings/llm-providers"),

  save: (payload: {
    provider_name: string;
    selected_model: string;
    api_key?: string;
    base_url?: string | null;
    temperature: number;
    max_tokens: number;
    set_as_default?: boolean;
  }) =>
    request<LLMProviderSummary>("/settings/llm-providers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  test: (
    provider: string,
    payload?: { api_key?: string; model?: string; base_url?: string }
  ) =>
    request<ConnectionTestResult>(`/settings/llm-providers/${provider}/test`, {
      method: "POST",
      body: JSON.stringify(payload || {}),
    }),

  setDefault: (payload: { provider_name: string; selected_model?: string }) =>
    request<LLMProviderSummary>("/settings/llm-providers/default", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteCredentials: (provider: string) =>
    request<void>(`/settings/llm-providers/${provider}`, {
      method: "DELETE",
    }),
};

export const enhancementApi = {
  getStatus: (noteId: string) =>
    request<EnhancementStatus>(`/notes/${noteId}/enhancement-status`),

  enhance: (noteId: string, options: EnhancementOptions) =>
    request<EnhancementStatus>(`/notes/${noteId}/enhance`, {
      method: "POST",
      body: JSON.stringify(options),
    }),

  enhanceStream: async (
    noteId: string,
    options: EnhancementOptions,
    onEvent: (event: { type: string; node?: string; status?: EnhancementStatus; message?: string }) => void
  ): Promise<void> => {
    const token = useAppStore.getState().token;
    const res = await fetch(`${API_BASE}/notes/${noteId}/enhance?stream=true`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(options),
    });
    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(res.status, err?.detail || "Enhancement failed");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const part of parts) {
        const line = part
          .split("\n")
          .find((l) => l.startsWith("data: "));
        if (line) {
          const parsed = JSON.parse(line.slice(6));
          onEvent(parsed);
        }
      }
    }
  },

  approve: (
    noteId: string,
    payload: {
      mode: "accept_all" | "accept_selected" | "custom_edit";
      custom_content?: string;
      apply_entities?: boolean;
      apply_tasks?: boolean;
      apply_flashcards?: boolean;
    }
  ) =>
    request<Note>(`/notes/${noteId}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  reject: (noteId: string, reason?: string) =>
    request<Note>(`/notes/${noteId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
};

export const searchProvidersApi = {
  list: () => request<SearchProviderSummary[]>("/settings/search-providers"),

  save: (payload: {
    provider_name: string;
    api_key?: string;
    auto_search_enabled: boolean;
    max_results: number;
    search_trigger_mode: "auto" | "always" | "manual";
    set_as_default?: boolean;
  }) =>
    request<SearchProviderSummary>("/settings/search-providers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  test: (provider: string, api_key?: string) =>
    request<SearchConnectionResult>(`/settings/search-providers/${provider}/test`, {
      method: "POST",
      body: JSON.stringify({ api_key: api_key || undefined }),
    }),

  deleteCredentials: (provider: string) =>
    request<void>(`/settings/search-providers/${provider}`, {
      method: "DELETE",
    }),
};

export const knowledgeApi = {
  search: (query: string, limit = 10) =>
    request<KnowledgeSearchResponse>("/knowledge/search", {
      method: "POST",
      body: JSON.stringify({ query, limit }),
    }),

  related: (noteId: string) =>
    request<RelatedNoteItem[]>(`/notes/${noteId}/related`),

  reindex: () =>
    request<{
      indexed_notes: number;
      indexed_chunks: number;
      provider_name: string;
      model_name: string;
    }>("/knowledge/reindex", { method: "POST" }),

  listEmbeddingProviders: () =>
    request<EmbeddingProviderSummary[]>("/settings/embedding-providers"),

  saveEmbeddingProvider: (payload: {
    provider_name: string;
    selected_model: string;
    api_key?: string;
    base_url?: string | null;
  }) =>
    request<EmbeddingProviderSummary[]>("/settings/embedding-providers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export const graphApi = {
  get: () => request<KnowledgeGraphResponse>("/knowledge/graph"),
  suggest: () => request<GraphEdgeItem[]>("/knowledge/graph/suggest", { method: "POST" }),
  updateRelationship: (
    id: string,
    payload: {
      approval_status?: "approved" | "rejected" | "suggested";
      relationship_type?: string;
      evidence?: string;
    }
  ) =>
    request<GraphEdgeItem>(`/knowledge/relationships/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};

export const tasksApi = {
  list: (params: { status?: string; priority?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.status) q.set("status", params.status);
    if (params.priority) q.set("priority", params.priority);
    const qs = q.toString();
    return request<TaskItem[]>(`/tasks${qs ? `?${qs}` : ""}`);
  },
  create: (payload: {
    title: string;
    description?: string;
    priority?: "low" | "medium" | "high";
    due_date?: string | null;
    assignee?: string | null;
  }) =>
    request<TaskItem>("/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (
    id: string,
    payload: {
      title?: string;
      status?: "pending" | "in_progress" | "completed";
      priority?: "low" | "medium" | "high";
    }
  ) =>
    request<TaskItem>(`/tasks/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  delete: (id: string) =>
    request<void>(`/tasks/${id}`, { method: "DELETE" }),
};

export const learningApi = {
  listFlashcards: (dueOnly = false) =>
    request<FlashcardItem[]>(`/flashcards${dueOnly ? "?due_only=true" : ""}`),
  reviewFlashcard: (id: string, quality: number) =>
    request<FlashcardItem>(`/flashcards/${id}/review`, {
      method: "POST",
      body: JSON.stringify({ quality }),
    }),
  listQuizzes: () => request<QuizQuestionItem[]>("/quizzes"),
  generateStudy: (noteId: string) =>
    request<{ flashcards_created: number; quizzes_created: number }>(
      `/notes/${noteId}/generate-study`,
      { method: "POST" }
    ),
};

export const chatApi = {
  threads: () => request<ChatThreadItem[]>("/chat/threads"),
  messages: (threadId: string) =>
    request<ChatMessageItem[]>(`/chat/threads/${threadId}/messages`),
  deleteThread: (threadId: string) =>
    request<void>(`/chat/threads/${threadId}`, { method: "DELETE" }),
  stream: async (
    payload: { message: string; thread_id?: string | null; use_web_search?: boolean },
    onEvent: (evt: {
      type: string;
      content?: string;
      message?: string;
      thread_id?: string;
      tool_calls?: Record<string, unknown>[];
      citations?: unknown[];
      thread?: ChatThreadItem;
      assistant_message?: ChatMessageItem;
    }) => void
  ): Promise<void> => {
    const token = useAppStore.getState().token;
    const res = await fetch(`${API_BASE}/chat?stream=true`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(res.status, err?.detail || "Chat request failed");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const part of parts) {
        const line = part.split("\n").find((l) => l.startsWith("data: "));
        if (line) {
          onEvent(JSON.parse(line.slice(6)));
        }
      }
    }
  },
};
