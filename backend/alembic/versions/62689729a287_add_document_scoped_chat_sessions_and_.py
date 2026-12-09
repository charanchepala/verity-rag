
"""add document scoped chat sessions and message metadata

Revision ID: 62689729a287
Revises: 8d0c137d467b
Create Date: 2026-12-07 01:08:23.119247

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# Revision identifiers
revision: str = "62689729a287"

down_revision: Union[str, Sequence[str], None] = (
    "8d0c137d467b"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add document-scoped sessions and structured messages."""

    # ======================================================
    # CHAT SESSIONS
    # ======================================================

    op.add_column(
        "chat_sessions",
        sa.Column(
            "document_id",
            sa.Uuid(),
            nullable=False,
        ),
    )

    op.create_foreign_key(
        "fk_chat_sessions_document_id",
        "chat_sessions",
        "documents",
        ["document_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_index(
        "ix_chat_sessions_document_id",
        "chat_sessions",
        ["document_id"],
        unique=False,
    )

    op.create_check_constraint(
        "ck_chat_sessions_title_nonempty",
        "chat_sessions",
        "length(btrim(title)) > 0",
    )

    # ======================================================
    # CHAT MESSAGES
    # ======================================================

    op.add_column(
        "chat_messages",
        sa.Column(
            "sequence_number",
            sa.Integer(),
            nullable=False,
        ),
    )

    op.add_column(
        "chat_messages",
        sa.Column(
            "rag_metadata",
            postgresql.JSONB(
                none_as_null=True,
                astext_type=sa.Text(),
            ),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "ck_chat_messages_valid_role",
        "chat_messages",
        "role IN ('user', 'assistant')",
    )

    op.create_check_constraint(
        "ck_chat_messages_positive_sequence",
        "chat_messages",
        "sequence_number > 0",
    )

    op.create_check_constraint(
        "ck_chat_messages_content_nonempty",
        "chat_messages",
        "length(btrim(content)) > 0",
    )

    op.create_check_constraint(
        "ck_chat_messages_role_metadata",
        "chat_messages",
        """
        (
            role = 'user'
            AND rag_metadata IS NULL
        )
        OR
        (
            role = 'assistant'
            AND rag_metadata IS NOT NULL
            AND jsonb_typeof(rag_metadata) = 'object'
        )
        """,
    )

    op.create_unique_constraint(
        "uq_chat_messages_session_sequence",
        "chat_messages",
        ["session_id", "sequence_number"],
    )


def downgrade() -> None:
    """Remove document scope and structured message metadata."""

    # ======================================================
    # CHAT MESSAGES
    # ======================================================

    op.drop_constraint(
        "uq_chat_messages_session_sequence",
        "chat_messages",
        type_="unique",
    )

    op.drop_constraint(
        "ck_chat_messages_role_metadata",
        "chat_messages",
        type_="check",
    )

    op.drop_constraint(
        "ck_chat_messages_content_nonempty",
        "chat_messages",
        type_="check",
    )

    op.drop_constraint(
        "ck_chat_messages_positive_sequence",
        "chat_messages",
        type_="check",
    )

    op.drop_constraint(
        "ck_chat_messages_valid_role",
        "chat_messages",
        type_="check",
    )

    op.drop_column(
        "chat_messages",
        "rag_metadata",
    )

    op.drop_column(
        "chat_messages",
        "sequence_number",
    )

    # ======================================================
    # CHAT SESSIONS
    # ======================================================

    op.drop_constraint(
        "ck_chat_sessions_title_nonempty",
        "chat_sessions",
        type_="check",
    )

    op.drop_index(
        "ix_chat_sessions_document_id",
        table_name="chat_sessions",
    )

    op.drop_constraint(
        "fk_chat_sessions_document_id",
        "chat_sessions",
        type_="foreignkey",
    )

    op.drop_column(
        "chat_sessions",
        "document_id",
    )
