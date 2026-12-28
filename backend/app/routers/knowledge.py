"""Knowledge documents and the AI assistant."""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import documents, rag, vector_store
from app.config import get_settings
from app.database import utcnow
from app.models import ChatMessage, ChatSession, DocumentChunk, Feedback, KnowledgeDocument, User
from app.schemas import AnswerOut, Category, ChatMessageOut, ChatSessionOut, DocumentOut, FeedbackIn, QuestionIn
from app.security import AdminUser, CurrentUser, DbSession
from app.services.records import audit

router = APIRouter(prefix="/api", tags=["Knowledge and assistant"])


# ---------- Documents ----------
@router.get("/documents", response_model=list[DocumentOut])
def list_documents(user: CurrentUser, db: DbSession):
    rows = db.execute(
        select(KnowledgeDocument, func.count(DocumentChunk.id))
        .outerjoin(DocumentChunk)
        .group_by(KnowledgeDocument.id)
        .order_by(KnowledgeDocument.id.desc())
    ).all()
    return [DocumentOut.model_validate(d).model_copy(update={"chunk_count": n}) for d, n in rows]


def store_document(
    db: Session, user: User | None, title: str, file_name: str, data: bytes, category: str | None
) -> KnowledgeDocument:
    """Save the file, its rows in MySQL and its vectors in FAISS."""
    file_type = documents.detect_type(file_name, data)
    pieces = documents.extract_chunks(file_type, data)
    vectors = vector_store.get_embedder().encode([text for _, text in pieces])  # slow part before any write

    # The stored name is random, so a user-supplied name never becomes a path.
    path = get_settings().upload_dir / f"{uuid.uuid4().hex}.{file_type}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        document = KnowledgeDocument(
            title=title, file_name=file_name[-255:], stored_name=path.name, file_type=file_type,
            file_size=len(data), category=category, uploaded_by=user.id if user else None,
        )
        document.chunks = [
            DocumentChunk(chunk_index=i, page_number=page, content=text) for i, (page, text) in enumerate(pieces)
        ]
        db.add(document)
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    vector_store.add(db, document.chunks, vectors)
    return document


@router.post("/documents", response_model=DocumentOut, status_code=201)
def upload_document(
    request: Request,
    user: AdminUser,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(min_length=3, max_length=200)],
    category: Annotated[Category | None, Form()] = None,
):
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"The file is larger than {get_settings().max_upload_mb} MB.")
    try:
        document = store_document(db, user, title.strip(), file.filename or "", data, category)
    except documents.InvalidDocument as error:
        raise HTTPException(422, str(error)) from None
    audit(db, request, user, "document.uploaded", "document", document.id, title)
    db.commit()
    return DocumentOut.model_validate(document).model_copy(update={"chunk_count": len(document.chunks)})


@router.get("/documents/{document_id}/file")
def download_document(document_id: int, user: CurrentUser, db: DbSession):
    document = db.get(KnowledgeDocument, document_id)
    path = get_settings().upload_dir / document.stored_name if document else None
    if path is None or not path.is_file():
        raise HTTPException(404, "Document not found.")
    return FileResponse(path, filename=document.file_name)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, request: Request, user: AdminUser, db: DbSession):
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        raise HTTPException(404, "Document not found.")
    chunk_ids = list(db.scalars(select(DocumentChunk.id).where(DocumentChunk.document_id == document_id)))
    path = get_settings().upload_dir / document.stored_name
    audit(db, request, user, "document.deleted", "document", document.id, document.title)
    db.delete(document)
    db.commit()
    vector_store.remove(db, chunk_ids)
    path.unlink(missing_ok=True)


# ---------- Assistant ----------
def own_session(db: Session, session_id: int, user: User) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(404, "Conversation not found.")
    return session


@router.post("/chat", response_model=AnswerOut)
def ask(data: QuestionIn, user: CurrentUser, db: DbSession):
    session = own_session(db, data.session_id, user) if data.session_id else None
    result = rag.answer(db, data.question)
    if session is None:
        session = ChatSession(user_id=user.id, title=data.question[:120])
        db.add(session)
        db.flush()
    session.updated_at = utcnow()
    question = ChatMessage(
        session_id=session.id, role="user", content=data.question, sources=[],
        is_knowledge_gap=result.mode == "no_match",
    )
    db.add(question)
    db.flush()
    answer = ChatMessage(
        session_id=session.id, role="assistant", content=result.text, sources=result.sources,
        top_score=round(result.top_score, 4), mode=result.mode,
    )
    db.add(answer)
    db.commit()
    return AnswerOut(session_id=session.id, question=question, answer=answer)


@router.get("/chat/sessions", response_model=list[ChatSessionOut])
def list_sessions(user: CurrentUser, db: DbSession):
    return db.scalars(
        select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.updated_at.desc()).limit(50)
    ).all()


@router.get("/chat/sessions/{session_id}", response_model=list[ChatMessageOut])
def get_messages(session_id: int, user: CurrentUser, db: DbSession):
    own_session(db, session_id, user)
    rows = db.execute(
        select(ChatMessage, Feedback.is_helpful)
        .outerjoin(Feedback, Feedback.message_id == ChatMessage.id)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id)
    ).all()
    return [ChatMessageOut.model_validate(m).model_copy(update={"is_helpful": helpful}) for m, helpful in rows]


@router.delete("/chat/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, user: CurrentUser, db: DbSession):
    db.delete(own_session(db, session_id, user))
    db.commit()


@router.put("/chat/messages/{message_id}/feedback", status_code=204)
def give_feedback(message_id: int, data: FeedbackIn, user: CurrentUser, db: DbSession):
    message = db.get(ChatMessage, message_id)
    if message is None or message.role != "assistant":
        raise HTTPException(404, "Answer not found.")
    own_session(db, message.session_id, user)
    feedback = db.scalar(select(Feedback).where(Feedback.message_id == message_id, Feedback.user_id == user.id))
    if feedback is None:
        feedback = Feedback(message_id=message_id, user_id=user.id)
        db.add(feedback)
    feedback.is_helpful, feedback.comment = data.is_helpful, data.comment
    db.commit()
