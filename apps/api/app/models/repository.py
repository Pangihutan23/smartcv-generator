from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

from app.core.repository_catalog import CATALOG_NAMES, CATEGORIES, Category, FieldSpec
from app.db.base import Base

metadata = Base.metadata


def owned_table(
    name: str, *columns: Column | UniqueConstraint | ForeignKeyConstraint | CheckConstraint
) -> Table:
    table = Table(
        name,
        metadata,
        Column("id", Uuid, primary_key=True, default=uuid4),
        Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        *columns,
    )
    Index(f"ix_{name}_owner_updated", table.c.user_id, table.c.updated_at, table.c.id)
    return table


def field_column(field: FieldSpec) -> Column:
    types = {
        "text": String(255),
        "long": Text(),
        "date": Date(),
        "boolean": Boolean(),
        "number": Float(),
        "url": String(2083),
        "list": ARRAY(Text()),
        "choice": String(32),
        "section": Uuid(),
        "json": JSONB(),
    }
    defaults = {
        "boolean": text("false"),
        "list": text("ARRAY[]::text[]"),
        "json": text("'{}'::jsonb"),
    }
    default = text("4") if field.name == "gpa_scale" else defaults.get(field.kind)
    return Column(
        field.name,
        types[field.kind],
        nullable=not field.required and default is None,
        server_default=default,
    )


def owner_reference(
    column: str, target: str, *, ondelete: str = "RESTRICT"
) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["user_id", column], [f"{target}.user_id", f"{target}.id"], ondelete=ondelete
    )


catalogs = {
    name: owned_table(
        name,
        *(
            field_column(field)
            for category in CATEGORIES
            if category.path == name
            for field in category.fields
            if field.name in names
        ),
        Column("normalized_name", Text, nullable=False),
        UniqueConstraint("user_id", "normalized_name", name=f"uq_{name}_owner_name"),
        UniqueConstraint("user_id", "id", name=f"uq_{name}_owner_id"),
    )
    for name, names in CATALOG_NAMES.items()
}


def category_table(category: Category) -> Table:
    catalog_fields = CATALOG_NAMES.get(category.path, ())
    columns = [field_column(field) for field in category.fields if field.name not in catalog_fields]
    constraints = []
    fields = {field.name for field in category.fields}
    if "start_date" in fields:
        constraints.append(CheckConstraint("end_date >= start_date", name="date_order"))
    if category.active_field:
        constraints.append(
            CheckConstraint(f"NOT {category.active_field} OR end_date IS NULL", name="active_end")
        )
    if category.path == "education":
        constraints.append(
            CheckConstraint(
                "gpa_scale BETWEEN 1 AND 100 AND (gpa IS NULL OR gpa BETWEEN 0 AND gpa_scale)",
                name="gpa_scale",
            )
        )
    if category.path == "certifications":
        constraints.append(CheckConstraint("expiration_date >= issue_date", name="date_order"))
    if category.path == "skills":
        constraints.append(
            CheckConstraint("years_of_experience >= 0", name="nonnegative_experience")
        )
    if category.skill_links or category.path in {"skills", "custom-sections"}:
        constraints.append(UniqueConstraint("user_id", "id", name=f"uq_{category.table}_owner_id"))
    if category.path in catalogs:
        columns.append(Column("catalog_id", Uuid, nullable=False))
        constraints.extend(
            (
                owner_reference("catalog_id", category.path),
                UniqueConstraint("user_id", "catalog_id", name=f"uq_{category.table}_catalog"),
            )
        )
    if category.path == "custom-entries":
        constraints.append(owner_reference("section_id", "custom_sections"))
    if category.path == "custom-sections":
        columns.append(Column("normalized_name", Text, nullable=False))
        constraints.append(
            UniqueConstraint("user_id", "normalized_name", name="uq_custom_sections_owner_name")
        )
    table = owned_table(category.table, *columns, *constraints)
    if category.path == "custom-entries":
        Index("ix_custom_entries_section", table.c.user_id, table.c.section_id)
    return table


tables = {category.path: category_table(category) for category in CATEGORIES}


def skill_link(category: Category) -> Table:
    table = owned_table(
        f"{category.table}_skills",
        Column("entry_id", Uuid, nullable=False),
        Column("skill_id", Uuid, nullable=False),
        owner_reference("entry_id", category.table, ondelete="CASCADE"),
        owner_reference("skill_id", "user_skills"),
        UniqueConstraint("user_id", "entry_id", "skill_id", name=f"uq_{category.table}_skill_link"),
    )
    Index(f"ix_{table.name}_skill", table.c.user_id, table.c.skill_id)
    return table


links = {category.path: skill_link(category) for category in CATEGORIES if category.skill_links}
