"""Account-scoped activity and recorded evaluation results."""

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.auth import CurrentUser, Database
from app.models import ChatMessage, ChatSession, Document
from app.models.evaluation_result import BenchmarkRun

router = APIRouter(tags=["Workspace"])


@router.get("/dashboard")
def dashboard(db: Database, user_id: CurrentUser):
    owned_documents = (Document.user_id == user_id, Document.deleted_at.is_(None))
    owned_sessions = (*owned_documents, ChatSession.user_id == user_id)
    sessions = select(ChatSession).join(Document).where(*owned_sessions)
    status = ChatMessage.rag_metadata["status"].as_string()
    outcomes = db.execute(
        select(status, func.count()).select_from(ChatMessage)
        .join(ChatSession).join(Document).where(
            *owned_sessions, ChatMessage.role == "assistant", status.is_not(None),
        ).group_by(status)
    ).all()
    activity = db.scalars(sessions.order_by(ChatSession.updated_at.desc(), ChatSession.id).limit(6))
    return {
        "document_count": db.scalar(select(func.count()).select_from(Document).where(*owned_documents)),
        "conversation_count": db.scalar(select(func.count()).select_from(sessions.subquery())),
        "outcomes": dict(outcomes),
        "recent_conversations": [
            {"id": session.id, "title": session.title, "updated_at": session.updated_at}
            for session in activity
        ],
    }


@router.get("/evaluation")
def evaluations(db: Database, user_id: CurrentUser):
    rows = db.execute(
        select(BenchmarkRun, Document.filename).join(Document)
        .where(Document.user_id == user_id, Document.deleted_at.is_(None))
        .order_by(BenchmarkRun.created_at.desc(), BenchmarkRun.id).limit(20)
    )
    return {"items": [
        {"id": run.id, "document_name": name, "created_at": run.created_at, **run.report}
        for run, name in rows
    ]}
