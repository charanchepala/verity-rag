"""Exercise the HTTP API against PostgreSQL with a deterministic provider."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, select

from app.api.routes import documents
from app.core.config import settings
from app.database import SessionLocal
from app.generation.constants import CANONICAL_ABSTENTION
from app.main import app
from app.models import ChatSession, Document, User
from app.models.evaluation_result import BenchmarkRun
from app.services import chat_service
from test_chat_message_repository import build_metadata


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "AUTH_SECRET", SecretStr("integration-test-key-only-" * 2))
    monkeypatch.setattr(documents, "UPLOAD_DIR", tmp_path)
    emails = [f"{uuid4()}@example.test" for _ in range(2)]
    client = TestClient(app)
    try:
        yield client, emails
    finally:
        with SessionLocal.begin() as db:
            users = select(User.id).where(User.email.in_(emails))
            db.execute(delete(ChatSession).where(ChatSession.user_id.in_(users)))
            db.execute(delete(Document).where(Document.user_id.in_(users)))
            db.execute(delete(User).where(User.email.in_(emails)))
        client.close()


def test_document_chat_and_account_isolation(api, monkeypatch):
    client, emails = api
    password = "integration password only"
    assert client.get("/api/documents").status_code == 401

    def register(email):
        response = client.post("/api/auth/register", json={"email": email, "password": password})
        assert response.status_code == 201
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    owner, outsider = map(register, emails)
    login = client.post("/api/auth/login", json={"email": emails[0], "password": password})
    assert login.status_code == 200
    invalid = client.post("/api/auth/login", json={"email": emails[0], "password": "secret"})
    assert invalid.status_code == 422
    assert "secret" not in invalid.text
    forged = {"Authorization": owner["Authorization"] + "x"}
    assert client.get("/api/documents", headers=forged).status_code == 401

    pdf = Path(__file__).with_name("test_document.pdf").read_bytes()
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 1024)
    oversized_request = client.post(
        "/api/documents/upload", headers=owner,
        files={"file": ("oversized.pdf", b"%PDF-" + bytes(70 * 1024), "application/pdf")},
    )
    assert oversized_request.status_code == 413
    assert oversized_request.json()["code"] == "http_413"
    oversized = client.post(
        "/api/documents/upload", headers=owner,
        files={"file": ("oversized.pdf", b"%PDF-" + bytes(1024), "application/pdf")},
    )
    assert oversized.status_code == 413
    assert list(documents.UPLOAD_DIR.iterdir()) == []
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 20 * 1024 * 1024)

    malformed = client.post(
        "/api/documents/upload", headers=owner,
        files={"file": ("malformed.pdf", b"%PDF-1.7\ninvalid", "application/pdf")},
    )
    assert malformed.status_code == 400
    monkeypatch.setattr(settings, "MAX_UPLOAD_PAGES", 1)
    benchmark = Path(__file__).with_name("test_data") / "verity_knowledge_base.pdf"
    over_pages = client.post(
        "/api/documents/upload", headers=owner,
        files={"file": ("benchmark.pdf", benchmark.read_bytes(), "application/pdf")},
    )
    assert over_pages.status_code == 400
    monkeypatch.setattr(settings, "MAX_UPLOAD_PAGES", 250)
    assert list(documents.UPLOAD_DIR.iterdir()) == []

    assert documents.indexing_slots.acquire(blocking=False)
    assert documents.indexing_slots.acquire(blocking=False)
    try:
        overloaded = client.post(
            "/api/documents/upload", headers=owner,
            files={"file": ("sample.pdf", pdf, "application/pdf")},
        )
        assert overloaded.status_code == 429
    finally:
        documents.indexing_slots.release()
        documents.indexing_slots.release()

    upload = client.post(
        "/api/documents/upload", headers=owner,
        files={"file": ("sample.pdf", pdf, "application/pdf")},
    )
    assert upload.status_code == 201
    document_id = upload.json()["document_id"]
    assert client.get(f"/api/documents/{document_id}", headers=outsider).status_code == 404
    assert client.get("/api/documents", headers=outsider).json()["items"] == []
    sessions = "/api/chat/sessions"
    payload = {"document_id": document_id, "title": "Integration test"}
    assert client.post(sessions, headers=outsider, json=payload).status_code == 404
    created = client.post(sessions, headers=owner, json=payload)
    assert created.status_code == 201
    session = f"{sessions}/{created.json()['id']}"
    messages = f"{session}/messages"
    assert client.get(session, headers=outsider).status_code == 404
    assert client.get(messages, headers=outsider).status_code == 404
    assert client.delete(f"/api/documents/{document_id}", headers=outsider).status_code == 404
    assert client.delete(f"/api/documents/{document_id}", headers=owner).status_code == 409
    assert client.patch(session, headers=outsider, json={"title": "Denied"}).status_code == 404
    assert client.delete(session, headers=outsider).status_code == 404

    def abstain(db, question, document_id, top_k, *, release_read_transaction):
        assert release_read_transaction
        return {
            **build_metadata(UUID(document_id)).model_dump(mode="json"),
            "question": question,
            "answer": CANONICAL_ABSTENTION,
        }

    monkeypatch.setattr(chat_service, "run_rag_pipeline", abstain)
    assert client.post(messages, headers=outsider, json={"question": "Denied"}).status_code == 404
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(
            lambda question: client.post(messages, headers=owner, json={"question": question}),
            ["First question?", "Second question?"],
        ))
    assert [response.status_code for response in responses] == [201, 201]
    history = client.get(messages, headers=owner).json()
    assert history["total"] == 4
    dashboard = client.get("/api/dashboard", headers=owner).json()
    assert dashboard["document_count"] == 1
    assert dashboard["conversation_count"] == 1
    assert dashboard["outcomes"] == {"insufficient_context": 2}
    assert client.get("/api/dashboard", headers=outsider).json()["outcomes"] == {}

    with SessionLocal.begin() as db:
        db.add(BenchmarkRun(document_id=UUID(document_id), report={"top_k": 3}))
    assert client.get("/api/evaluation", headers=owner).json()["items"][0]["top_k"] == 3
    assert client.get("/api/evaluation", headers=outsider).json() == {"items": []}
    assert [item["sequence_number"] for item in history["items"]] == [1, 2, 3, 4]
    assert [item["content"] for item in history["items"][1::2]] == [CANONICAL_ABSTENTION] * 2
    assert client.patch(session, headers=owner, json={"title": "Renamed"}).json()["title"] == "Renamed"
    assert client.delete(session, headers=owner).status_code == 204
    assert client.get(messages, headers=owner).status_code == 404
    assert client.delete(f"/api/documents/{document_id}", headers=owner).status_code == 204
    assert client.get(f"/api/documents/{document_id}", headers=owner).status_code == 404
    assert client.post(sessions, headers=owner, json=payload).status_code == 404
    assert client.get("/api/evaluation", headers=owner).json() == {"items": []}
    assert (documents.UPLOAD_DIR / upload.json()["stored_filename"]).is_file()

    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.email == emails[0]))
        user.is_active = False
    assert client.get("/api/documents", headers=owner).status_code == 401


def test_browser_session_contract(api):
    client, emails = api
    web = {"X-Verity-Client": "web"}
    registration = client.post(
        "/api/auth/register", headers=web,
        json={"email": emails[0], "password": "browser integration password"},
    )
    assert registration.status_code == 201
    assert registration.json() == {"authenticated": True}
    assert "HttpOnly" in registration.headers["set-cookie"]
    assert client.get("/api/auth/me").json()["email"] == emails[0]
    assert client.post("/api/chat/sessions", json={"document_id": str(uuid4())}).status_code == 401
    assert client.post("/api/auth/logout").status_code == 403
    assert client.post("/api/auth/logout", headers=web).status_code == 204
    assert client.get("/api/auth/me").status_code == 401
