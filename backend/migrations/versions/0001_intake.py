"""Tenant-scoped intake records. Frozen schema independent of the live ORM."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def identity():
    return (
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def scoped():
    return (
        *identity(),
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("tenant.id"), nullable=False),
        sa.UniqueConstraint("tenant_id", "id"),
    )


def upgrade() -> None:
    op.create_table(
        "tenant",
        *identity(),
        sa.Column("slug", sa.String(), unique=True, nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("kind IN ('pilot','eval','test')", name="tenant_kind"),
    )
    op.create_table(
        "brand",
        *scoped(),
        sa.Column("external_name", sa.String(), nullable=False),
        sa.UniqueConstraint("tenant_id", "external_name"),
    )
    op.create_table(
        "customer",
        *scoped(),
        sa.Column("contact_tag", sa.LargeBinary(), nullable=False),
        sa.UniqueConstraint("tenant_id", "contact_tag"),
    )
    op.create_table(
        "shipment",
        *scoped(),
        sa.Column("brand_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("awb_tag", sa.LargeBinary(), nullable=False),
        sa.Column("awb_value_enc", sa.LargeBinary(), nullable=False),
        sa.UniqueConstraint("tenant_id", "awb_tag"),
        sa.ForeignKeyConstraint(["tenant_id", "brand_id"], ["brand.tenant_id", "brand.id"]),
        sa.ForeignKeyConstraint(
            ["tenant_id", "customer_id"], ["customer.tenant_id", "customer.id"]
        ),
    )
    op.create_table(
        "ndr",
        *scoped(),
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("external_id_tag", sa.LargeBinary(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.UniqueConstraint("tenant_id", "external_id_tag"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id"], ["shipment.tenant_id", "shipment.id"]
        ),
        sa.CheckConstraint("attempt_no > 0", name="positive_attempt"),
    )


def downgrade() -> None:
    for table in ("ndr", "shipment", "customer", "brand", "tenant"):
        op.drop_table(table)
