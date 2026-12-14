from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.knowledge import ExtractedTask
from app.models.note import Note
from app.models.user import User
from app.schemas.advanced import TaskCreateRequest, TaskResponse, TaskUpdateRequest

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=List[TaskResponse])
def list_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user-owned tasks extracted from notes or created manually."""
    filters = [ExtractedTask.user_id == current_user.id]
    if status_filter:
        filters.append(ExtractedTask.status == status_filter)
    if priority:
        filters.append(ExtractedTask.priority == priority)
    rows = list(
        db.scalars(
            select(ExtractedTask)
            .where(*filters)
            .order_by(desc(ExtractedTask.created_at))
        ).all()
    )
    return [TaskResponse.model_validate(t) for t in rows]


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a task owned by the authenticated user."""
    if payload.note_id:
        note = db.scalar(
            select(Note).where(
                Note.id == payload.note_id, Note.user_id == current_user.id
            )
        )
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Note not found."
            )

    task = ExtractedTask(
        user_id=current_user.id,
        note_id=payload.note_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status=payload.status,
        due_date=payload.due_date,
        assignee=payload.assignee,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return TaskResponse.model_validate(task)


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: UUID,
    payload: TaskUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update task properties or completion status."""
    task = db.scalar(
        select(ExtractedTask).where(
            ExtractedTask.id == task_id, ExtractedTask.user_id == current_user.id
        )
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found."
        )

    if payload.title is not None:
        task.title = payload.title.strip()
    if payload.description is not None:
        task.description = payload.description.strip()
    if payload.priority is not None:
        task.priority = payload.priority
    if payload.status is not None:
        task.status = payload.status
    if payload.due_date is not None:
        task.due_date = payload.due_date
    if payload.assignee is not None:
        task.assignee = payload.assignee

    db.commit()
    db.refresh(task)
    return TaskResponse.model_validate(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a user-owned task."""
    task = db.scalar(
        select(ExtractedTask).where(
            ExtractedTask.id == task_id, ExtractedTask.user_id == current_user.id
        )
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found."
        )
    db.delete(task)
    db.commit()
