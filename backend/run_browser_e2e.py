"""Serve an isolated browser test app and run Playwright against it."""

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import delete, select
import uvicorn

from app.api.routes import documents
from app.core.config import settings
from app.database import SessionLocal
from app.generation.constants import CANONICAL_ABSTENTION
from app.main import app
from app.models import ChatSession, Document, User
from test_verification_service import create_assessment, create_llm_response
from test_verified_rag_pipeline import create_generation_response


def run(live: bool):
    prefix = f"verity-e2e-{uuid4().hex}"
    emails = [f"{prefix}-{label}@example.test" for label in ("owner", "other")]
    environment = dict(os.environ, VERITY_E2E_PREFIX=prefix, VERITY_E2E_LIVE="1" if live else "0")
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    selected_source = "S1"

    def generate(*, system_prompt, user_prompt):
        nonlocal selected_source
        if "rover's laser altimeter" in user_prompt:
            return create_generation_response(answer=CANONICAL_ABSTENTION)
        for match in re.finditer(r"\[Source: (S\d+)\](.*?)(?=\[Source: S\d+\]|END OF SOURCE CONTEXT)", user_prompt, re.S):
            content = " ".join(match.group(2).split())
            sentence = re.search(r"Authorization determines what an authenticated identity is allowed to do", content, re.I)
            if sentence:
                selected_source = match.group(1)
                return create_generation_response(answer=f"{sentence.group(0)}. [{selected_source}]")
        raise RuntimeError("The benchmark answer was absent from retrieved passages.")

    def ground(**kwargs):
        return create_llm_response([create_assessment(source_id=selected_source)])

    with ExitStack() as stack:
        directory = stack.enter_context(TemporaryDirectory(prefix="verity-browser-uploads-"))
        stack.enter_context(patch.object(documents, "UPLOAD_DIR", Path(directory)))
        stack.enter_context(patch.object(settings, "AUTH_SECRET", SecretStr(secrets.token_urlsafe(48))))
        stack.enter_context(patch.object(settings, "AUTH_COOKIE_SECURE", False))
        if not live:
            stack.enter_context(patch("app.generation.answer_generator.generate_llm_response", generate))
            stack.enter_context(patch("app.generation.grounding_verifier.generate_llm_response", ground))
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8110, access_log=False))
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 40
            while not server.started and thread.is_alive() and monotonic() < deadline:
                sleep(.1)
            if not server.started:
                raise RuntimeError("The browser test API did not start on port 8110.")
            return subprocess.call(
                ["node", "node_modules/@playwright/test/cli.js", "test"],
                cwd=frontend, env=environment,
            )
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            with SessionLocal.begin() as db:
                owners = select(User.id).where(User.email.in_(emails))
                db.execute(delete(ChatSession).where(ChatSession.user_id.in_(owners)))
                db.execute(delete(Document).where(Document.user_id.in_(owners)))
                db.execute(delete(User).where(User.email.in_(emails)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use Groq for the two benchmark questions.")
    raise SystemExit(run(parser.parse_args().live))
