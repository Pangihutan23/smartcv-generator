"""Store appearance separately for each CV."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0006_cv_design_settings"
down_revision = "0005_cv_assistant"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cvs",
        sa.Column("design_settings", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
    )


def downgrade():
    op.drop_column("cvs", "design_settings")
