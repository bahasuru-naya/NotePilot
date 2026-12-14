import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, HelpCircle, RotateCw, Sparkles } from "lucide-react";
import { learningApi, notesApi } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge, Card } from "@/components/ui/Card";

export function FlashcardsPage() {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<"flashcards" | "quiz">("flashcards");
  const [cardIndex, setCardIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [selectedNoteId, setSelectedNoteId] = useState("");
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});

  const { data: flashcards = [] } = useQuery({
    queryKey: ["flashcards"],
    queryFn: () => learningApi.listFlashcards(false),
  });

  const { data: quizzes = [] } = useQuery({
    queryKey: ["quizzes"],
    queryFn: learningApi.listQuizzes,
  });

  const { data: notesData } = useQuery({
    queryKey: ["notes-for-study"],
    queryFn: () => notesApi.list({}),
  });

  const generateMutation = useMutation({
    mutationFn: (noteId: string) => learningApi.generateStudy(noteId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["flashcards"] });
      queryClient.invalidateQueries({ queryKey: ["quizzes"] });
    },
  });

  const reviewMutation = useMutation({
    mutationFn: ({ id, quality }: { id: string; quality: number }) =>
      learningApi.reviewFlashcard(id, quality),
    onSuccess: () => {
      setFlipped(false);
      setCardIndex((idx) =>
        flashcards.length > 0 ? (idx + 1) % flashcards.length : 0
      );
      queryClient.invalidateQueries({ queryKey: ["flashcards"] });
    },
  });

  const currentCard = flashcards[cardIndex];

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-primary" />
            Flashcards & Quizzes
          </h1>
          <p className="text-sm text-muted-foreground">
            Spaced-repetition study decks and revision quizzes generated from
            your notes.
          </p>
        </div>

        <div className="flex gap-2">
          <Button
            variant={mode === "flashcards" ? "default" : "outline"}
            size="sm"
            onClick={() => setMode("flashcards")}
          >
            Flashcards ({flashcards.length})
          </Button>
          <Button
            variant={mode === "quiz" ? "default" : "outline"}
            size="sm"
            onClick={() => setMode("quiz")}
          >
            Quiz Mode ({quizzes.length})
          </Button>
        </div>
      </div>

      {/* Generate from Note */}
      <Card className="p-4 flex flex-wrap items-center gap-3">
        <select
          aria-label="Select note for study generation"
          value={selectedNoteId}
          onChange={(e) => setSelectedNoteId(e.target.value)}
          className="h-9 flex-1 min-w-[200px] rounded-lg border border-input bg-background px-3 text-sm"
        >
          <option value="">Select a note to generate study deck...</option>
          {(notesData?.items ?? []).map((n) => (
            <option key={n.id} value={n.id}>
              {n.title}
            </option>
          ))}
        </select>
        <Button
          disabled={!selectedNoteId || generateMutation.isPending}
          onClick={() => generateMutation.mutate(selectedNoteId)}
        >
          <Sparkles className="h-4 w-4" />
          {generateMutation.isPending
            ? "Generating..."
            : "Generate Flashcards & Quiz"}
        </Button>
      </Card>

      {mode === "flashcards" ? (
        currentCard ? (
          <Card className="p-8 space-y-6 text-center">
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span>
                Card {cardIndex + 1} of {flashcards.length}
              </span>
              <Badge>
                Interval: {currentCard.interval_days}d · {currentCard.difficulty}
              </Badge>
            </div>

            <button
              type="button"
              onClick={() => setFlipped((v) => !v)}
              className="w-full rounded-xl border border-border bg-muted/30 p-8 min-h-[180px] flex flex-col items-center justify-center gap-3 transition hover:border-primary/50"
            >
              <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                {flipped ? "Answer" : "Question (Click to flip)"}
              </span>
              <p className="text-lg font-medium leading-relaxed">
                {flipped ? currentCard.back : currentCard.front}
              </p>
              <RotateCw className="h-4 w-4 text-muted-foreground mt-2" />
            </button>

            <div className="flex justify-center gap-3">
              <Button
                variant="outline"
                onClick={() =>
                  reviewMutation.mutate({ id: currentCard.id, quality: 2 })
                }
              >
                Again (1d)
              </Button>
              <Button
                variant="secondary"
                onClick={() =>
                  reviewMutation.mutate({ id: currentCard.id, quality: 4 })
                }
              >
                Good
              </Button>
              <Button
                onClick={() =>
                  reviewMutation.mutate({ id: currentCard.id, quality: 5 })
                }
              >
                Easy
              </Button>
            </div>
          </Card>
        ) : (
          <Card className="p-8 text-center text-sm text-muted-foreground">
            No flashcards yet. Select a note above and click Generate Flashcards
            & Quiz.
          </Card>
        )
      ) : quizzes.length > 0 ? (
        <div className="space-y-4">
          {quizzes.map((q, idx) => {
            const picked = quizAnswers[q.id];
            return (
              <Card key={q.id} className="p-5 space-y-3">
                <div className="flex items-start gap-2">
                  <HelpCircle className="h-4 w-4 text-primary mt-0.5 shrink-0" />
                  <p className="text-sm font-semibold">
                    {idx + 1}. {q.question}
                  </p>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {q.options.map((opt) => {
                    const isPicked = picked === opt;
                    const isCorrect = opt === q.correct_answer;
                    let cls =
                      "border-border bg-background hover:border-primary/40";
                    if (picked) {
                      if (isCorrect)
                        cls =
                          "border-emerald-500 bg-emerald-50 dark:bg-emerald-950/40";
                      else if (isPicked)
                        cls = "border-red-500 bg-red-50 dark:bg-red-950/40";
                    }
                    return (
                      <button
                        key={opt}
                        type="button"
                        onClick={() =>
                          setQuizAnswers((prev) => ({ ...prev, [q.id]: opt }))
                        }
                        className={`rounded-lg border p-2.5 text-left text-xs transition ${cls}`}
                      >
                        {opt}
                      </button>
                    );
                  })}
                </div>
                {picked && q.explanation && (
                  <p className="text-xs text-muted-foreground">
                    Explanation: {q.explanation}
                  </p>
                )}
              </Card>
            );
          })}
        </div>
      ) : (
        <Card className="p-8 text-center text-sm text-muted-foreground">
          No quiz questions yet. Generate study materials from a note above.
        </Card>
      )}
    </div>
  );
}
