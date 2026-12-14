import re
from typing import Dict, List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from pgvector.sqlalchemy import Vector
from sqlalchemy import delete, func, select, type_coerce
from sqlalchemy.orm import Session

from app.agents.utils import strip_html
from app.core.security import encrypt_secret
from app.models.knowledge import NoteChunk, NoteEmbedding
from app.models.note import Note
from app.models.provider import EncryptedProviderCredential
from app.models.user import UserSettings
from app.providers.embeddings.base import cosine_similarity
from app.providers.embeddings.factory import EmbeddingProviderFactory
from app.providers.ollama_provider import normalize_ollama_url
from app.schemas.knowledge import (
    EmbeddingProviderSummary,
    EmbeddingProviderUpdateRequest,
    KnowledgeSearchHit,
    KnowledgeSearchResponse,
    ReindexResponse,
    RelatedNoteItem,
)


def chunk_note_text(
    title: str,
    html_or_text: str,
    max_chars: int = 700,
    overlap_chars: int = 120,
) -> List[str]:
    """
    Split a note into meaningful overlapping chunks while keeping title context.
    """
    plain = strip_html(html_or_text)
    full_text = f"{title.strip()}\n\n{plain}".strip() if plain else title.strip()
    if not full_text:
        return []
    if len(full_text) <= max_chars:
        return [full_text]

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", full_text) if p.strip()]
    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(para):
                end = min(len(para), start + max_chars)
                chunks.append(para[start:end].strip())
                if end == len(para):
                    break
                start = max(0, end - overlap_chars)
        elif len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current.strip())
            tail = current[-overlap_chars:] if current and overlap_chars > 0 else ""
            current = f"{tail}\n\n{para}".strip() if tail else para

    if current.strip():
        chunks.append(current.strip())
    return chunks


def _keyword_overlap_score(query: str, text: str) -> float:
    q_tokens = set(re.findall(r"[a-z0-9]{2,}", query.lower()))
    if not q_tokens:
        return 0.0
    t_tokens = set(re.findall(r"[a-z0-9]{2,}", text.lower()))
    if not t_tokens:
        return 0.0
    return len(q_tokens & t_tokens) / len(q_tokens)


class KnowledgeService:
    """Manages note chunking, pgvector embeddings, hybrid search, and related notes."""

    def __init__(self, db: Session):
        self.db = db

    async def index_note(self, note: Note) -> int:
        """Chunk and embed a single user-owned note."""
        chunks_text = chunk_note_text(note.title, note.current_content)

        # Delete previous chunks (cascades to note_embeddings)
        existing_chunk_ids = list(
            self.db.scalars(
                select(NoteChunk.id).where(
                    NoteChunk.note_id == note.id, NoteChunk.user_id == note.user_id
                )
            ).all()
        )
        if existing_chunk_ids:
            self.db.execute(
                delete(NoteEmbedding).where(
                    NoteEmbedding.chunk_id.in_(existing_chunk_ids)
                )
            )
            self.db.execute(
                delete(NoteChunk).where(NoteChunk.id.in_(existing_chunk_ids))
            )

        if not chunks_text:
            self.db.flush()
            return 0

        resolved = EmbeddingProviderFactory.resolve_for_user(self.db, note.user_id)
        try:
            vectors = await resolved.provider.embed_texts(
                chunks_text,
                model=resolved.model,
                api_key=resolved.api_key,
                base_url=resolved.base_url,
            )
        except Exception:
            # Graceful fallback to local deterministic embeddings if external embed API is unavailable
            local = EmbeddingProviderFactory.get_provider("local")
            vectors = await local.embed_texts(chunks_text, model=local.default_model)
            resolved_provider_name = local.provider_name
            resolved_model_name = local.default_model
        else:
            resolved_provider_name = resolved.provider.provider_name
            resolved_model_name = resolved.model

        for idx, (text, vec) in enumerate(zip(chunks_text, vectors)):
            chunk = NoteChunk(
                note_id=note.id,
                user_id=note.user_id,
                chunk_index=idx,
                content=text,
                token_count=len(text.split()),
                chunk_metadata={"title": note.title, "note_type": note.note_type},
            )
            self.db.add(chunk)
            self.db.flush()
            self.db.add(
                NoteEmbedding(
                    chunk_id=chunk.id,
                    user_id=note.user_id,
                    provider_name=resolved_provider_name,
                    model_name=resolved_model_name,
                    dimensions=len(vec),
                    embedding=vec,
                )
            )

        self.db.flush()
        return len(chunks_text)

    async def reindex_all_notes(self, user_id: UUID) -> ReindexResponse:
        notes = list(
            self.db.scalars(
                select(Note).where(Note.user_id == user_id, Note.is_archived.is_(False))
            ).all()
        )
        total_chunks = 0
        for note in notes:
            total_chunks += await self.index_note(note)
        self.db.commit()
        resolved = EmbeddingProviderFactory.resolve_for_user(self.db, user_id)
        return ReindexResponse(
            indexed_notes=len(notes),
            indexed_chunks=total_chunks,
            provider_name=resolved.provider.provider_name,
            model_name=resolved.model,
        )

    async def hybrid_search(
        self, user_id: UUID, query: str, limit: int = 10
    ) -> KnowledgeSearchResponse:
        resolved = EmbeddingProviderFactory.resolve_for_user(self.db, user_id)
        try:
            query_vec = await resolved.provider.embed_query(
                query,
                model=resolved.model,
                api_key=resolved.api_key,
                base_url=resolved.base_url,
            )
            used_provider = resolved.provider.provider_name
            used_model = resolved.model
        except Exception:
            local = EmbeddingProviderFactory.get_provider("local")
            query_vec = await local.embed_query(query, model=local.default_model)
            used_provider = local.provider_name
            used_model = local.default_model

        dialect = self.db.bind.dialect.name if self.db.bind else "sqlite"

        if dialect == "postgresql":
            vec_col = type_coerce(NoteEmbedding.embedding, Vector(1536))
            vec_dist = vec_col.cosine_distance(query_vec)
            fts_rank = func.ts_rank_cd(
                func.to_tsvector("english", NoteChunk.content),
                func.plainto_tsquery("english", query),
            )
            stmt = (
                select(
                    Note,
                    NoteChunk,
                    (1.0 - vec_dist).label("vector_score"),
                    fts_rank.label("text_score"),
                )
                .join(NoteChunk, NoteChunk.note_id == Note.id)
                .join(NoteEmbedding, NoteEmbedding.chunk_id == NoteChunk.id)
                .where(
                    Note.user_id == user_id,
                    Note.is_archived.is_(False),
                )
                .order_by(((1.0 - vec_dist) * 0.7 + fts_rank * 0.3).desc())
                .limit(limit * 3)
            )
            rows = self.db.execute(stmt).all()
            scored_rows = [
                (
                    note,
                    chunk,
                    max(0.0, float(v_score or 0.0)),
                    max(0.0, float(t_score or 0.0)),
                )
                for note, chunk, v_score, t_score in rows
            ]
        else:
            stmt = (
                select(Note, NoteChunk, NoteEmbedding)
                .join(NoteChunk, NoteChunk.note_id == Note.id)
                .join(NoteEmbedding, NoteEmbedding.chunk_id == NoteChunk.id)
                .where(
                    Note.user_id == user_id,
                    Note.is_archived.is_(False),
                )
            )
            rows = self.db.execute(stmt).all()
            scored_rows = []
            for note, chunk, emb in rows:
                v_score = max(0.0, cosine_similarity(query_vec, list(emb.embedding)))
                t_score = _keyword_overlap_score(
                    query, f"{note.title} {chunk.content}"
                )
                scored_rows.append((note, chunk, v_score, t_score))

        # Deduplicate by note_id keeping best-scoring chunk per note
        best_by_note: Dict[UUID, KnowledgeSearchHit] = {}
        for note, chunk, v_score, t_score in scored_rows:
            combined = 0.7 * v_score + 0.3 * t_score
            existing = best_by_note.get(note.id)
            if not existing or combined > existing.combined_score:
                best_by_note[note.id] = KnowledgeSearchHit(
                    note_id=note.id,
                    title=note.title,
                    note_type=note.note_type,
                    chunk_index=chunk.chunk_index,
                    snippet=chunk.content[:280],
                    vector_score=round(v_score, 4),
                    text_score=round(t_score, 4),
                    combined_score=round(combined, 4),
                    updated_at=note.updated_at,
                )

        ranked = sorted(
            best_by_note.values(), key=lambda h: h.combined_score, reverse=True
        )[:limit]

        return KnowledgeSearchResponse(
            query=query,
            provider_name=used_provider,
            model_name=used_model,
            results=ranked,
        )

    async def get_related_notes(
        self, note_id: UUID, user_id: UUID, limit: int = 5
    ) -> List[RelatedNoteItem]:
        source = self.db.scalar(
            select(Note).where(Note.id == note_id, Note.user_id == user_id)
        )
        if not source:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Note not found."
            )

        query_text = f"{source.title}\n{strip_html(source.current_content)[:1200]}"
        search_res = await self.hybrid_search(user_id, query_text, limit=limit + 3)
        related: List[RelatedNoteItem] = []
        for hit in search_res.results:
            if hit.note_id == note_id:
                continue
            related.append(
                RelatedNoteItem(
                    note_id=hit.note_id,
                    title=hit.title,
                    note_type=hit.note_type,
                    similarity_score=hit.combined_score,
                    snippet=hit.snippet,
                )
            )
            if len(related) >= limit:
                break
        return related

    def list_embedding_providers(self, user_id: UUID) -> List[EmbeddingProviderSummary]:
        settings = self.db.scalar(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        creds = {
            c.provider_name: c
            for c in self.db.scalars(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "embedding",
                )
            ).all()
        }
        prefs = (settings.preferences or {}) if settings else {}
        active_name = settings.default_embedding_provider if settings else "local"
        if active_name not in {p.provider_name for p in EmbeddingProviderFactory.list_providers()}:
            active_name = "local"

        items: List[EmbeddingProviderSummary] = []
        for provider in EmbeddingProviderFactory.list_providers():
            cred = creds.get(provider.provider_name)
            is_default = provider.provider_name == active_name
            items.append(
                EmbeddingProviderSummary(
                    provider_name=provider.provider_name,
                    display_name=provider.display_name,
                    requires_api_key=provider.requires_api_key,
                    supports_base_url=provider.supports_base_url,
                    is_default=is_default,
                    selected_model=(
                        settings.default_embedding_model
                        if is_default and settings
                        else provider.default_model
                    ),
                    base_url=(
                        prefs.get("embedding_base_url")
                        if is_default and provider.supports_base_url
                        else provider.default_base_url
                    ),
                    has_api_key=cred is not None,
                    masked_api_key=cred.masked_hint if cred else None,
                    available_models=provider.list_models(),
                )
            )
        return items

    def update_embedding_provider(
        self, user_id: UUID, payload: EmbeddingProviderUpdateRequest
    ) -> List[EmbeddingProviderSummary]:
        try:
            provider = EmbeddingProviderFactory.get_provider(payload.provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        settings = self.db.scalar(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        if not settings:
            settings = UserSettings(user_id=user_id)
            self.db.add(settings)
            self.db.flush()

        settings.default_embedding_provider = provider.provider_name
        settings.default_embedding_model = payload.selected_model.strip()

        prefs = dict(settings.preferences or {})
        if provider.supports_base_url:
            try:
                prefs["embedding_base_url"] = normalize_ollama_url(payload.base_url)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
                )
        settings.preferences = prefs

        if payload.api_key and payload.api_key.strip():
            ciphertext, nonce, masked = encrypt_secret(payload.api_key.strip())
            cred = self.db.scalar(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "embedding",
                    EncryptedProviderCredential.provider_name == provider.provider_name,
                )
            )
            if not cred:
                self.db.add(
                    EncryptedProviderCredential(
                        user_id=user_id,
                        provider_type="embedding",
                        provider_name=provider.provider_name,
                        encrypted_api_key=ciphertext,
                        nonce=nonce,
                        masked_hint=masked,
                    )
                )
            else:
                cred.encrypted_api_key = ciphertext
                cred.nonce = nonce
                cred.masked_hint = masked
                cred.key_version += 1

        self.db.commit()
        return self.list_embedding_providers(user_id)
