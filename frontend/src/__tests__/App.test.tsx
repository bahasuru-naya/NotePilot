import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppRoutes } from "@/App";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { AIProvidersSettings } from "@/components/settings/AIProvidersSettings";
import { EmbeddingSettings } from "@/components/settings/EmbeddingSettings";
import { WebSearchSettings } from "@/components/settings/WebSearchSettings";
import { EnhancementCompareView } from "@/components/editor/EnhancementCompareView";
import { TasksPage } from "@/pages/TasksPage";
import { FlashcardsPage } from "@/pages/FlashcardsPage";
import { AssistantPage } from "@/pages/AssistantPage";

describe("NotePilot Phase 1 Frontend", () => {
  it("renders Login page with NotePilot branding", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getByText("Sign in to NotePilot")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("renders Register page noting Groq default provider", () => {
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>
    );
    expect(
      screen.getByText("Create your NotePilot account")
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Groq is pre-configured as default/i)
    ).toBeInTheDocument();
  });

  it("redirects unauthenticated users from protected workspace to login", () => {
    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/"]}>
          <AppRoutes />
        </MemoryRouter>
      </QueryClientProvider>
    );
    expect(screen.getByText("Sign in to NotePilot")).toBeInTheDocument();
  });

  it("renders Settings AI Providers UI with Groq selected by default and secure password input", async () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={qc}>
        <AIProvidersSettings />
      </QueryClientProvider>
    );

    expect(screen.getByText("Provider: Groq")).toBeInTheDocument();
    const apiKeyInput = screen.getByLabelText(/API Key/i);
    expect(apiKeyInput).toHaveAttribute("type", "password");
    const customModelInput = screen.getByLabelText(/Enter model name/i);
    await userEvent.clear(customModelInput);
    await userEvent.type(customModelInput, "qwen/qwen3.8-27b");
    expect(customModelInput).toHaveValue("qwen/qwen3.8-27b");
    expect(
      screen.getByRole("button", { name: /Save Configuration/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Test Connection/i })
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Test Connection/i }));
  });

  it("renders EnhancementCompareView with side-by-side original vs AI-enhanced and HITL controls", () => {
    render(
      <EnhancementCompareView
        originalContent="<p>Original text</p>"
        enhancement={{
          execution_id: "exec-1",
          note_id: "note-1",
          status: "awaiting_approval",
          llm_provider: "groq",
          model_name: "llama-3.3-70b-versatile",
          iteration_count: 1,
          duration_ms: 200,
          note_type: "technical",
          detected_topics: ["ai"],
          enhanced_content: "<h2>Enhanced</h2><p>Improved text</p>",
          summary_short: "Summary",
          summary_detailed: "Detailed",
          key_takeaways: ["Point 1"],
          concept_explanations: [],
          extracted_entities: [{ name: "AI" }],
          extracted_tasks: [],
          generated_flashcards: [],
          web_sources: [
            {
              title: "pgvector Docs",
              url: "https://github.com/pgvector/pgvector",
              snippet: "Vector similarity for Postgres",
              provider_name: "tavily",
            },
          ],
          external_additions: [],
          evaluation_results: { meaning_preservation_score: 0.98 },
          steps: [],
          updated_at: null,
        }}
        onApprove={() => {}}
        onReject={() => {}}
        isSubmitting={false}
      />
    );

    expect(screen.getByText("Original User Content")).toBeInTheDocument();
    expect(screen.getByText("AI-Enhanced Candidate")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Accept All/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Reject/i })).toBeInTheDocument();
    expect(screen.getByText("pgvector Docs")).toBeInTheDocument();
  });

  it("renders WebSearchSettings with masked password input and trigger options", () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={qc}>
        <WebSearchSettings />
      </QueryClientProvider>
    );

    expect(screen.getByText("Search Provider: Tavily Search")).toBeInTheDocument();
    expect(screen.getByLabelText(/Search API Key/i)).toHaveAttribute(
      "type",
      "password"
    );
    expect(
      screen.getByRole("button", { name: /Save Search Configuration/i })
    ).toBeInTheDocument();
  });

  it("renders EmbeddingSettings with provider selector and re-index action", () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={qc}>
        <EmbeddingSettings />
      </QueryClientProvider>
    );

    expect(
      screen.getByText("Embedding Provider: Local Built-in Embeddings")
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Re-index Knowledge Base/i })
    ).toBeInTheDocument();
  });

  it("renders TasksPage, FlashcardsPage, and AssistantPage cleanly", () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <TasksPage />
          <FlashcardsPage />
          <AssistantPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(screen.getByText("Tasks")).toBeInTheDocument();
    expect(screen.getByText("Flashcards & Quizzes")).toBeInTheDocument();
    expect(
      screen.getByText("Personal Knowledge AI Assistant")
    ).toBeInTheDocument();
  });
});
