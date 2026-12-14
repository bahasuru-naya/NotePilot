import { useState } from "react";
import { Check, Edit3, Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Badge, Card } from "@/components/ui/Card";
import { RichTextEditor } from "@/components/editor/RichTextEditor";
import type { EnhancementStatus } from "@/types";

interface EnhancementCompareViewProps {
  originalContent: string;
  enhancement: EnhancementStatus;
  onApprove: (payload: {
    mode: "accept_all" | "accept_selected" | "custom_edit";
    custom_content?: string;
    apply_entities: boolean;
    apply_tasks: boolean;
    apply_flashcards: boolean;
  }) => void;
  onReject: () => void;
  isSubmitting: boolean;
}

export function EnhancementCompareView({
  originalContent,
  enhancement,
  onApprove,
  onReject,
  isSubmitting,
}: EnhancementCompareViewProps) {
  const [editing, setEditing] = useState(false);
  const [editedContent, setEditedContent] = useState(
    enhancement.enhanced_content || ""
  );
  const [applyEntities, setApplyEntities] = useState(true);
  const [applyTasks, setApplyTasks] = useState(true);
  const [applyFlashcards, setApplyFlashcards] = useState(true);

  const evalRes = enhancement.evaluation_results || {};

  return (
    <Card className="p-5 space-y-4 border-primary/40">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold">
            AI Enhancement Review (Human-in-the-Loop)
          </h3>
          <Badge>{enhancement.note_type}</Badge>
          {enhancement.llm_provider && (
            <Badge className="uppercase">{enhancement.llm_provider}</Badge>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {typeof evalRes.meaning_preservation_score === "number" && (
            <Badge>
              Meaning Fidelity:{" "}
              {Math.round(evalRes.meaning_preservation_score * 100)}%
            </Badge>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setEditedContent(enhancement.enhanced_content || "");
              setEditing((v) => !v);
            }}
          >
            <Edit3 className="h-3.5 w-3.5" />
            {editing ? "Preview" : "Modify Enhanced"}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onReject}
            disabled={isSubmitting}
          >
            <X className="h-3.5 w-3.5 text-red-500" />
            Reject
          </Button>
          <Button
            type="button"
            size="sm"
            disabled={isSubmitting}
            onClick={() =>
              onApprove({
                mode: editing ? "custom_edit" : "accept_all",
                custom_content: editing ? editedContent : undefined,
                apply_entities: applyEntities,
                apply_tasks: applyTasks,
                apply_flashcards: applyFlashcards,
              })
            }
          >
            <Check className="h-3.5 w-3.5" />
            {editing ? "Save Modified & Approve" : "Accept All"}
          </Button>
        </div>
      </div>

      {/* Selective Extraction Toggles */}
      <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
        <label className="inline-flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={applyEntities}
            onChange={(e) => setApplyEntities(e.target.checked)}
          />
          Save Entities ({enhancement.extracted_entities.length})
        </label>
        <label className="inline-flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={applyTasks}
            onChange={(e) => setApplyTasks(e.target.checked)}
          />
          Save Tasks ({enhancement.extracted_tasks.length})
        </label>
        <label className="inline-flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={applyFlashcards}
            onChange={(e) => setApplyFlashcards(e.target.checked)}
          />
          Save Flashcards ({enhancement.generated_flashcards.length})
        </label>
      </div>

      {/* Side-by-Side Comparison */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-border bg-muted/30 p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-muted-foreground">
              Original User Content
            </span>
            <Badge>Preserved</Badge>
          </div>
          <div
            className="prose prose-sm max-w-none text-sm leading-relaxed"
            dangerouslySetInnerHTML={{
              __html: originalContent || "<p>(Empty)</p>",
            }}
          />
        </div>

        <div className="rounded-xl border border-primary/30 bg-accent/20 p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-primary">
              AI-Enhanced Candidate
            </span>
            <Badge className="bg-primary/10 text-primary border-primary/20">
              AI Generated
            </Badge>
          </div>
          {editing ? (
            <RichTextEditor
              content={editedContent}
              onChange={setEditedContent}
            />
          ) : (
            <div
              className="prose prose-sm max-w-none text-sm leading-relaxed"
              dangerouslySetInnerHTML={{
                __html: enhancement.enhanced_content || "<p>(No output)</p>",
              }}
            />
          )}
        </div>
      </div>

      {enhancement.web_sources && enhancement.web_sources.length > 0 && (
        <div className="rounded-xl border border-border bg-muted/20 p-4 space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Verified Web Research Sources ({enhancement.web_sources.length})
          </p>
          <ul className="space-y-1.5 text-xs">
            {enhancement.web_sources.map((src, idx) => (
              <li key={idx} className="flex flex-col gap-0.5">
                <a
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-medium text-primary hover:underline"
                >
                  {src.title}
                </a>
                <span className="text-muted-foreground line-clamp-1">
                  {src.snippet}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
