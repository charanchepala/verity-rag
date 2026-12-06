
"""add page range provenance to document chunks

Revision ID: 8d0c137d467b
Revises: ad668b49acbd
Create Date: 2026-12-06 15:08:33.132369

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers, used by Alembic.
revision: str = "8d0c137d467b"
down_revision: Union[str, Sequence[str], None] = "ad668b49acbd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add page-range provenance to document chunks."""

    # Step 1: Add the column as nullable.
    op.add_column(
        "document_chunks",
        sa.Column(
            "page_end",
            sa.Integer(),
            nullable=True,
        ),
    )

    # Step 2: Backfill existing single-page chunks.
    op.execute(
        """
        UPDATE document_chunks
        SET page_end = page_number
        WHERE page_end IS NULL
        """
    )

    # Step 3: Enforce non-null page-end metadata.
    op.alter_column(
        "document_chunks",
        "page_end",
        existing_type=sa.Integer(),
        nullable=False,
    )

    # Step 4: Enforce positive page numbers.
    op.create_check_constraint(
        "ck_document_chunks_page_number_positive",
        "document_chunks",
        "page_number >= 1",
    )

    # Step 5: Enforce valid page ranges.
    op.create_check_constraint(
        "ck_document_chunks_page_range_valid",
        "document_chunks",
        "page_end >= page_number",
    )


def downgrade() -> None:
    """Remove page-range provenance."""

    op.drop_constraint(
        "ck_document_chunks_page_range_valid",
        "document_chunks",
        type_="check",
    )

    op.drop_constraint(
        "ck_document_chunks_page_number_positive",
        "document_chunks",
        type_="check",
    )

    op.drop_column(
        "document_chunks",
        "page_end",
    )
