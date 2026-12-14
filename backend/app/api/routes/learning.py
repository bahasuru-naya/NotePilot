from datetime import datetime, timezone
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.knowledge import Flashcard, QuizQuestion
from app.models.user import User
from app.schemas.advanced import (
    FlashcardResponse,
    FlashcardReviewRequest,
    QuizQuestionResponse,
    StudyGenerationResponse,
)
from app.services.learning_service import LearningService

router = APIRouter(tags=["learning"])


@router.get("/api/flashcards", response_model=List[FlashcardResponse])
def list_flashcards(
    due_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user flashcards (optionally filtered to due spaced-repetition cards)."""
    filters = [Flashcard.user_id == current_user.id]
    if due_only:
        now = datetime.now(timezone.utc)
        filters.append(
            or_(Flashcard.next_review_at.is_(None), Flashcard.next_review_at <= now)
        )
    cards = list(
        db.scalars(
            select(Flashcard).where(*filters).order_by(desc(Flashcard.created_at))
        ).all()
    )
    return [FlashcardResponse.model_validate(c) for c in cards]


@router.post("/api/flashcards/{flashcard_id}/review", response_model=FlashcardResponse)
def review_flashcard(
    flashcard_id: UUID,
    payload: FlashcardReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record spaced-repetition review quality (1-5) and compute next review date."""
    card = LearningService(db).review_flashcard(
        flashcard_id, current_user.id, payload.quality
    )
    return FlashcardResponse.model_validate(card)


@router.get("/api/quizzes", response_model=List[QuizQuestionResponse])
def list_quiz_questions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List generated multiple-choice quiz questions owned by the user."""
    questions = list(
        db.scalars(
            select(QuizQuestion)
            .where(QuizQuestion.user_id == current_user.id)
            .order_by(desc(QuizQuestion.created_at))
        ).all()
    )
    return [QuizQuestionResponse.model_validate(q) for q in questions]


@router.post(
    "/api/notes/{note_id}/generate-study",
    response_model=StudyGenerationResponse,
)
async def generate_study_materials(
    note_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate flashcards and multiple-choice quiz questions from a note."""
    return await LearningService(db).generate_study_materials(
        note_id, current_user.id
    )
