from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.knowledge import ExtractedEntity, ExtractedTask, Flashcard
from app.models.note import Note, NoteVersion
from app.repositories.note_repository import NoteRepository


class PersistenceNode:
    """
    Persists approved AI enhancement content as a new NoteVersion while keeping
    note.original_content immutable, and stores approved extracted entities,
    tasks, and flashcards.
    """

    def __init__(self, db: Session):
        self.db = db
        self.repo = NoteRepository(db)

    def apply_approval(
        self,
        note: Note,
        user_id: UUID,
        approved_content: str,
        summary: Optional[str],
        execution_id: Optional[UUID],
        entities: Optional[List[dict]] = None,
        tasks: Optional[List[dict]] = None,
        flashcards: Optional[List[dict]] = None,
    ) -> Note:
        note.enhanced_content = approved_content
        note.current_content = approved_content
        note.enhancement_status = "approved"

        next_version = self.repo.get_next_version_number(note.id)
        self.db.add(
            NoteVersion(
                note_id=note.id,
                user_id=user_id,
                version_number=next_version,
                version_type="ai_enhanced",
                title=note.title,
                content=approved_content,
                summary=summary or "AI-enhanced note version",
                diff_metadata={"execution_id": str(execution_id) if execution_id else None},
                execution_id=execution_id,
            )
        )

        for ent in entities or []:
            name = (ent.get("name") or "").strip()
            if name:
                self.db.add(
                    ExtractedEntity(
                        note_id=note.id,
                        user_id=user_id,
                        name=name[:180],
                        entity_type=(ent.get("entity_type") or "concept")[:60],
                        description=ent.get("description") or "",
                        confidence=float(ent.get("confidence", 0.85)),
                    )
                )

        for t in tasks or []:
            title = (t.get("title") or "").strip()
            if title:
                self.db.add(
                    ExtractedTask(
                        note_id=note.id,
                        user_id=user_id,
                        title=title[:255],
                        description=t.get("description") or "",
                        priority=(t.get("priority") or "medium")[:20],
                        assignee=t.get("assignee"),
                        requires_approval=False,
                    )
                )

        for fc in flashcards or []:
            front = (fc.get("front") or "").strip()
            back = (fc.get("back") or "").strip()
            if front and back:
                self.db.add(
                    Flashcard(
                        note_id=note.id,
                        user_id=user_id,
                        front=front,
                        back=back,
                        difficulty=(fc.get("difficulty") or "medium")[:20],
                    )
                )

        return note
