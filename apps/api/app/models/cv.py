"""CV documents and their owned snapshot hierarchy."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

metadata = Base.metadata


def timestamps():
    return (
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    )


def ordered():
    return (
        Column("display_order", Integer, nullable=False),
        CheckConstraint("display_order >= 0", name="order_nonnegative"),
    )


cvs = Table(
    "cvs",
    metadata,
    Column("design_settings", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("title", String(160), nullable=False),
    Column("cv_type", String(32), nullable=False),
    Column("target_position", String(160)),
    Column("target_company", String(160)),
    Column("description", Text),
    Column("language", String(16), nullable=False),
    Column("template_key", String(64), nullable=False),
    Column("template_version", Integer, nullable=False),
    Column("status", String(16), nullable=False, server_default="draft"),
    Column("personal_details_snapshot", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("revision", Integer, nullable=False, server_default=text("1")),
    Column("last_saved_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    *timestamps(),
    UniqueConstraint("user_id", "id"),
    CheckConstraint("status IN ('draft', 'archived')", name="valid_status"),
    CheckConstraint("revision > 0 AND template_version > 0", name="positive_versions"),
)

sections = Table(
    "cv_sections",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, nullable=False),
    Column("cv_id", Uuid, nullable=False, index=True),
    Column("section_key", String(64), nullable=False),
    Column("title", String(160), nullable=False),
    Column("section_type", String(16), nullable=False),
    Column("is_visible", Boolean, nullable=False, server_default=text("true")),
    Column("settings", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    *ordered(),
    *timestamps(),
    ForeignKeyConstraint(["user_id", "cv_id"], ["cvs.user_id", "cvs.id"], ondelete="CASCADE"),
    UniqueConstraint("user_id", "cv_id", "id"),
    UniqueConstraint("cv_id", "section_key", name="uq_cv_sections_key"),
    UniqueConstraint("cv_id", "display_order", deferrable=True, initially="DEFERRED"),
    CheckConstraint(
        "section_type IN ('personal', 'summary', 'repository', 'custom', 'manual')",
        name="valid_type",
    ),
)

items = Table(
    "cv_section_items",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, nullable=False),
    Column("cv_id", Uuid, nullable=False),
    Column("section_id", Uuid, nullable=False, index=True),
    Column("item_type", String(16), nullable=False),
    Column("source_category", String(64)),
    Column("source_id", Uuid),
    Column("content_snapshot", JSONB, nullable=False),
    Column("display_override", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    *ordered(),
    *timestamps(),
    ForeignKeyConstraint(
        ["user_id", "cv_id", "section_id"],
        ["cv_sections.user_id", "cv_sections.cv_id", "cv_sections.id"],
        ondelete="CASCADE",
    ),
    UniqueConstraint(
        "section_id", "source_category", "source_id", name="uq_cv_section_items_source"
    ),
    UniqueConstraint("section_id", "display_order", deferrable=True, initially="DEFERRED"),
    CheckConstraint(
        "(item_type = 'repository' AND source_category IS NOT NULL AND source_id IS NOT NULL) OR "
        "(item_type = 'manual' AND source_category IS NULL AND source_id IS NULL)",
        name="valid_source",
    ),
)

history = Table(
    "cv_assistant_history",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, nullable=False),
    Column("cv_id", Uuid, nullable=False, index=True),
    Column("section_id", Uuid, nullable=False),
    Column("item_id", Uuid, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("before", JSONB(none_as_null=True)),
    Column("after", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("restored_at", DateTime(timezone=True)),
    ForeignKeyConstraint(["user_id", "cv_id"], ["cvs.user_id", "cvs.id"], ondelete="CASCADE"),
)
