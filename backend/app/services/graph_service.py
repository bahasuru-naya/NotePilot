from collections import defaultdict
from typing import List
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.knowledge import ExtractedEntity
from app.models.note import Note, NoteRelationship
from app.schemas.advanced import (
    GraphEdgeItem,
    GraphNodeItem,
    KnowledgeGraphResponse,
    RelationshipUpdateRequest,
)
from app.services.knowledge_service import KnowledgeService

VALID_REL_TYPES = {
    "related_to",
    "depends_on",
    "part_of",
    "implements",
    "compared_with",
    "contradicts",
}


class KnowledgeGraphService:
    """Manages knowledge graph visualization, relationship suggestions, and user curation."""

    def __init__(self, db: Session):
        self.db = db

    def get_graph(self, user_id: UUID) -> KnowledgeGraphResponse:
        notes = list(
            self.db.scalars(
                select(Note).where(Note.user_id == user_id, Note.is_archived.is_(False))
            ).all()
        )
        entities = list(
            self.db.scalars(
                select(ExtractedEntity).where(ExtractedEntity.user_id == user_id)
            ).all()
        )
        entities_by_note = defaultdict(list)
        for ent in entities:
            if ent.name not in entities_by_note[ent.note_id]:
                entities_by_note[ent.note_id].append(ent.name)

        nodes = [
            GraphNodeItem(
                id=str(n.id),
                note_id=n.id,
                title=n.title,
                note_type=n.note_type,
                entities=entities_by_note[n.id][:8],
            )
            for n in notes
        ]

        edges = list(
            self.db.scalars(
                select(NoteRelationship).where(
                    NoteRelationship.user_id == user_id,
                    NoteRelationship.approval_status != "rejected",
                )
            ).all()
        )
        return KnowledgeGraphResponse(
            nodes=nodes,
            edges=[GraphEdgeItem.model_validate(e) for e in edges],
        )

    async def suggest_relationships(
        self, user_id: UUID, min_similarity: float = 0.25
    ) -> List[GraphEdgeItem]:
        """
        Discover candidate relationships between notes backed by semantic similarity
        and shared concepts, marking them 'suggested' for user approval.
        """
        notes = list(
            self.db.scalars(
                select(Note).where(Note.user_id == user_id, Note.is_archived.is_(False))
            ).all()
        )
        if len(notes) < 2:
            return []

        kb = KnowledgeService(self.db)
        created_edges: List[NoteRelationship] = []

        for source in notes[:20]:
            related = await kb.get_related_notes(source.id, user_id, limit=3)
            for hit in related:
                if hit.similarity_score < min_similarity:
                    continue
                exists = self.db.scalar(
                    select(NoteRelationship).where(
                        NoteRelationship.user_id == user_id,
                        or_(
                            (
                                (NoteRelationship.source_note_id == source.id)
                                & (NoteRelationship.target_note_id == hit.note_id)
                            ),
                            (
                                (NoteRelationship.source_note_id == hit.note_id)
                                & (NoteRelationship.target_note_id == source.id)
                            ),
                        ),
                    )
                )
                if exists:
                    continue

                rel = NoteRelationship(
                    user_id=user_id,
                    source_note_id=source.id,
                    target_note_id=hit.note_id,
                    relationship_type="related_to",
                    confidence=round(min(0.99, hit.similarity_score), 3),
                    evidence=f"Semantic similarity {round(hit.similarity_score * 100)}% with excerpt: {hit.snippet[:140]}",
                    approval_status="suggested",
                )
                self.db.add(rel)
                created_edges.append(rel)

        self.db.commit()
        return [GraphEdgeItem.model_validate(e) for e in created_edges]

    def update_relationship(
        self,
        relationship_id: UUID,
        user_id: UUID,
        payload: RelationshipUpdateRequest,
    ) -> GraphEdgeItem:
        rel = self.db.scalar(
            select(NoteRelationship).where(
                NoteRelationship.id == relationship_id,
                NoteRelationship.user_id == user_id,
            )
        )
        if not rel:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Relationship not found.",
            )

        if payload.approval_status is not None:
            rel.approval_status = payload.approval_status
        if payload.relationship_type is not None:
            rel_type = payload.relationship_type.strip().lower()
            if rel_type not in VALID_REL_TYPES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid relationship_type. Must be one of: {', '.join(sorted(VALID_REL_TYPES))}",
                )
            rel.relationship_type = rel_type
        if payload.evidence is not None:
            rel.evidence = payload.evidence.strip()

        self.db.commit()
        self.db.refresh(rel)
        return GraphEdgeItem.model_validate(rel)
