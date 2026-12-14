from datetime import datetime, timedelta, timezone
from typing import List
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.utils import invoke_structured_or_json, strip_html
from app.models.knowledge import Flashcard, QuizQuestion
from app.models.note import Note
from app.providers.factory import LLMFactory
from app.schemas.advanced import StudyGenerationResponse


class GeneratedCard(BaseModel):
    front: str
    back: str
    difficulty: str = "medium"


class GeneratedQuiz(BaseModel):
    question: str
    options: List[str] = Field(min_length=2, max_length=6)
    correct_answer: str
    explanation: str = ""


class StudyMaterialOutput(BaseModel):
    flashcards: List[GeneratedCard] = Field(default_factory=list)
    quizzes: List[GeneratedQuiz] = Field(default_factory=list)


class LearningService:
    """Manages flashcards, SM-2 spaced repetition scheduling, and quiz generation."""

    def __init__(self, db: Session):
        self.db = db

    def review_flashcard(
        self, flashcard_id: UUID, user_id: UUID, quality: int
    ) -> Flashcard:
        card = self.db.scalar(
            select(Flashcard).where(
                Flashcard.id == flashcard_id, Flashcard.user_id == user_id
            )
        )
        if not card:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Flashcard not found."
            )

        # SM-2 spaced repetition algorithm
        ef = card.ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        card.ease_factor = max(1.3, round(ef, 2))
        if quality < 3:
            card.interval_days = 1
        elif card.interval_days == 1:
            card.interval_days = 3
        else:
            card.interval_days = max(1, round(card.interval_days * card.ease_factor))

        card.next_review_at = datetime.now(timezone.utc) + timedelta(
            days=card.interval_days
        )
        self.db.commit()
        self.db.refresh(card)
        return card

    async def generate_study_materials(
        self, note_id: UUID, user_id: UUID
    ) -> StudyGenerationResponse:
        note = self.db.scalar(
            select(Note).where(Note.id == note_id, Note.user_id == user_id)
        )
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Note not found."
            )

        try:
            resolved = LLMFactory.resolve_for_user(self.db, user_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        plain = strip_html(note.current_content)
        system_prompt = (
            "You are NotePilot's Learning Assistant. "
            "Generate 3-5 study flashcards (front, back, difficulty) and "
            "2-4 multiple-choice quiz questions (question, 4 options, exact correct_answer matching one option, explanation) "
            "grounded strictly in the user's note."
        )
        user_prompt = f"Title: {note.title}\n\nNote:\n{plain[:4500]}"

        out = await invoke_structured_or_json(
            resolved.chat_model,
            resolved.capabilities,
            StudyMaterialOutput,
            system_prompt,
            user_prompt,
        )

        fc_count = 0
        for c in out.flashcards[:8]:
            if c.front.strip() and c.back.strip():
                self.db.add(
                    Flashcard(
                        note_id=note.id,
                        user_id=user_id,
                        front=c.front.strip(),
                        back=c.back.strip(),
                        difficulty=(c.difficulty or "medium")[:20],
                    )
                )
                fc_count += 1

        q_count = 0
        for q in out.quizzes[:6]:
            if q.question.strip() and q.options and q.correct_answer.strip():
                self.db.add(
                    QuizQuestion(
                        note_id=note.id,
                        user_id=user_id,
                        question=q.question.strip(),
                        options=q.options,
                        correct_answer=q.correct_answer.strip()[:255],
                        explanation=q.explanation.strip(),
                    )
                )
                q_count += 1

        self.db.commit()
        return StudyGenerationResponse(
            flashcards_created=fc_count, quizzes_created=q_count
        )
