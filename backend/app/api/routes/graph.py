from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.advanced import (
    GraphEdgeItem,
    KnowledgeGraphResponse,
    RelationshipUpdateRequest,
)
from app.services.graph_service import KnowledgeGraphService

router = APIRouter(prefix="/api/knowledge", tags=["knowledge-graph"])


@router.get("/graph", response_model=KnowledgeGraphResponse)
def get_knowledge_graph(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch user-owned note nodes, extracted entities, and graph edges."""
    return KnowledgeGraphService(db).get_graph(current_user.id)


@router.post("/graph/suggest", response_model=List[GraphEdgeItem])
async def suggest_graph_relationships(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Discover evidence-backed suggested relationships between notes."""
    return await KnowledgeGraphService(db).suggest_relationships(current_user.id)


@router.put("/relationships/{relationship_id}", response_model=GraphEdgeItem)
def update_graph_relationship(
    relationship_id: UUID,
    payload: RelationshipUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve, reject, or edit a suggested Knowledge Graph edge."""
    return KnowledgeGraphService(db).update_relationship(
        relationship_id, current_user.id, payload
    )
