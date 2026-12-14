export interface UserSettings {
  theme: string;
  default_llm_provider: string;
  default_embedding_provider: string;
  default_embedding_model: string;
  auto_enhance_on_import: boolean;
  auto_web_research: boolean;
  preferences: Record<string, unknown>;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  role: string;
  created_at: string;
  settings?: UserSettings | null;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Category {
  id: string;
  name: string;
  color: string;
  icon: string;
}

export interface Tag {
  id: string;
  name: string;
}

export interface Note {
  id: string;
  user_id: string;
  category_id: string | null;
  category: Category | null;
  title: string;
  original_content: string;
  current_content: string;
  enhanced_content: string | null;
  note_type: string;
  is_favorite: boolean;
  is_archived: boolean;
  enhancement_status: string;
  extra_metadata: Record<string, unknown>;
  tags: Tag[];
  created_at: string;
  updated_at: string;
}

export interface NoteListResponse {
  items: Note[];
  total: number;
}

export interface NoteVersion {
  id: string;
  note_id: string;
  version_number: number;
  version_type: string;
  title: string;
  content: string;
  summary: string | null;
  diff_metadata: Record<string, unknown>;
  created_at: string;
}

export interface DashboardSummary {
  total_notes: number;
  favorite_notes: number;
  recently_enhanced_count: number;
  pending_tasks_count: number;
  recent_notes: Note[];
  recently_enhanced_notes: Note[];
  default_llm_provider: string;
  default_llm_model: string;
}

export interface ModelCapabilities {
  supports_tool_calling: boolean;
  supports_structured_output: boolean;
  supports_streaming: boolean;
  supports_vision: boolean;
  max_context_tokens: number;
}

export interface ModelDescriptor {
  id: string;
  display_name: string;
  capabilities: ModelCapabilities;
}

export interface LLMProviderSummary {
  provider_name: string;
  display_name: string;
  requires_api_key: boolean;
  supports_base_url: boolean;
  selected_model: string;
  base_url: string | null;
  temperature: number;
  max_tokens: number;
  is_default: boolean;
  is_enabled: boolean;
  has_api_key: boolean;
  masked_api_key: string | null;
  last_test_status: "untested" | "connected" | "failed" | string;
  last_tested_at: string | null;
  available_models: ModelDescriptor[];
}

export interface ConnectionTestResult {
  success: boolean;
  provider_name: string;
  model: string;
  message: string;
  latency_ms: number;
  discovered_models: string[];
}

export interface WebSource {
  title: string;
  url: string;
  snippet: string;
  published_at?: string | null;
  provider_name: string;
}

export interface SearchProviderSummary {
  provider_name: string;
  display_name: string;
  is_default: boolean;
  auto_search_enabled: boolean;
  max_results: number;
  search_trigger_mode: "auto" | "always" | "manual" | string;
  has_api_key: boolean;
  masked_api_key: string | null;
  last_test_status: string;
}

export interface SearchConnectionResult {
  success: boolean;
  provider_name: string;
  message: string;
  latency_ms: number;
}

export interface KnowledgeSearchHit {
  note_id: string;
  title: string;
  note_type: string;
  chunk_index: number;
  snippet: string;
  vector_score: number;
  text_score: number;
  combined_score: number;
  updated_at: string;
}

export interface KnowledgeSearchResponse {
  query: string;
  provider_name: string;
  model_name: string;
  results: KnowledgeSearchHit[];
}

export interface RelatedNoteItem {
  note_id: string;
  title: string;
  note_type: string;
  similarity_score: number;
  snippet: string;
}

export interface EmbeddingProviderSummary {
  provider_name: string;
  display_name: string;
  requires_api_key: boolean;
  supports_base_url: boolean;
  is_default: boolean;
  selected_model: string;
  base_url: string | null;
  has_api_key: boolean;
  masked_api_key: string | null;
  available_models: { id: string; display_name: string; native_dimensions: number }[];
}

export interface GraphNodeItem {
  id: string;
  note_id: string;
  title: string;
  note_type: string;
  entities: string[];
}

export interface GraphEdgeItem {
  id: string;
  source_note_id: string;
  target_note_id: string;
  relationship_type: string;
  confidence: number;
  evidence: string;
  approval_status: "suggested" | "approved" | "rejected" | string;
}

export interface KnowledgeGraphResponse {
  nodes: GraphNodeItem[];
  edges: GraphEdgeItem[];
}

export interface TaskItem {
  id: string;
  note_id: string | null;
  title: string;
  description: string;
  priority: "low" | "medium" | "high" | string;
  status: "pending" | "in_progress" | "completed" | string;
  due_date: string | null;
  assignee: string | null;
  requires_approval: boolean;
  created_at: string;
  updated_at: string;
}

export interface FlashcardItem {
  id: string;
  note_id: string;
  front: string;
  back: string;
  difficulty: string;
  interval_days: number;
  ease_factor: number;
  next_review_at: string | null;
}

export interface QuizQuestionItem {
  id: string;
  note_id: string;
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
}

export interface ChatThreadItem {
  id: string;
  title: string;
  context_note_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface ChatCitation {
  source_type: "personal_note" | "web" | string;
  note_id?: string;
  title: string;
  url?: string;
  snippet?: string;
  score?: number;
}

export interface ChatMessageItem {
  id: string;
  thread_id: string;
  role: "user" | "assistant" | string;
  content: string;
  citations: ChatCitation[];
  tool_calls: Record<string, unknown>[];
  created_at: string;
}

export interface AgentStep {
  id: string;
  node_name: string;
  status: string;
  tools_invoked: string[];
  output_summary: Record<string, unknown>;
  duration_ms: number;
}

export interface EvaluationResults {
  passed?: boolean;
  grammar_score?: number;
  meaning_preservation_score?: number;
  original_retention_score?: number;
  issues?: string[];
  feedback?: string;
}

export interface EnhancementStatus {
  execution_id: string | null;
  note_id: string;
  status: string;
  llm_provider: string | null;
  model_name: string | null;
  iteration_count: number;
  duration_ms: number;
  note_type: string;
  detected_topics: string[];
  enhanced_content: string | null;
  summary_short: string;
  summary_detailed: string;
  key_takeaways: string[];
  concept_explanations: { term?: string; explanation?: string }[];
  extracted_entities: { name?: string; entity_type?: string; description?: string }[];
  extracted_tasks: { title?: string; priority?: string; assignee?: string }[];
  generated_flashcards: { front?: string; back?: string; difficulty?: string }[];
  web_sources: WebSource[];
  external_additions: { fact?: string; source_url?: string; source_title?: string; published_at?: string }[];
  evaluation_results: EvaluationResults;
  steps: AgentStep[];
  updated_at: string | null;
}

export interface EnhancementOptions {
  grammar: boolean;
  structure: boolean;
  concepts: boolean;
  summary: boolean;
  extract_tasks_entities: boolean;
  generate_flashcards: boolean;
  web_research?: boolean;
}
