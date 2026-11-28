"""Keep before and after text only for individually approved CV edits."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0005_cv_assistant"
down_revision = "0004_cv_builder"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cv_assistant_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("cv_id", sa.Uuid(), nullable=False),
        sa.Column("section_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("before", JSONB(none_as_null=True)),
        sa.Column("after", JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("restored_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["user_id", "cv_id"],
            ["cvs.user_id", "cvs.id"],
            ondelete="CASCADE",
            name="fk_cv_assistant_history_user_id_cvs",
        ),
    )
    op.create_index("ix_cv_assistant_history_cv_id", "cv_assistant_history", ["cv_id"])


def downgrade():
    op.drop_index("ix_cv_assistant_history_cv_id", table_name="cv_assistant_history")
    op.drop_table("cv_assistant_history")
