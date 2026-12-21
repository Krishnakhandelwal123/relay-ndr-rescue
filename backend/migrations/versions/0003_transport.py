"""transport"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_ndr_scope", "ndr", ["tenant_id", "shipment_id", "id"])
    op.create_table(
        "tms_scan",
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("feed", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "feed"),
    )
    op.create_table(
        "tms_operation",
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("ndr_id", sa.Uuid(), nullable=False),
        sa.Column("authorization_id", sa.Uuid(), nullable=False),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("payload_enc", sa.LargeBinary(), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("checks", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("baseline", sa.LargeBinary(), nullable=True),
        sa.Column("evidence", sa.LargeBinary(), nullable=True),
        sa.Column("last_error", sa.String(), nullable=True),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "state in ('pending','executing','verification_required','verified','rejected','manual_review')",
            name="operation_state",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "ndr_id"],
            ["ndr.tenant_id", "ndr.shipment_id", "ndr.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
        sa.UniqueConstraint("tenant_id", "authorization_id"),
        sa.UniqueConstraint("tenant_id", "shipment_id", "id"),
    )
    op.create_index(
        "ix_recovery", "tms_operation", ["tenant_id", "state", "lease_until"], unique=False
    )
    op.create_index(
        "uq_active_operation",
        "tms_operation",
        ["tenant_id", "shipment_id"],
        unique=True,
        postgresql_where=sa.text(
            "kind <> 'opt-out' AND state IN ('pending','executing','verification_required','manual_review')"
        ),
    )
    op.create_table(
        "transport_event",
        sa.Column("shipment_id", sa.Uuid(), nullable=False),
        sa.Column("operation_id", sa.Uuid(), nullable=True),
        sa.Column("ndr_id", sa.Uuid(), nullable=False),
        sa.Column("event", sa.String(), nullable=False),
        sa.Column("detail", sa.String(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "ndr_id"],
            ["ndr.tenant_id", "ndr.shipment_id", "ndr.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "operation_id"],
            ["tms_operation.tenant_id", "tms_operation.shipment_id", "tms_operation.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_timeline",
        "transport_event",
        ["tenant_id", "shipment_id", "created_at"],
        unique=False,
    )
    op.add_column(
        "customer", sa.Column("suppressed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("ndr", sa.Column("source_id_enc", sa.LargeBinary(), nullable=True))
    op.add_column("ndr", sa.Column("preferred_language", sa.String(), nullable=True))

    op.execute("""
        CREATE FUNCTION relay_sealed() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'sealed transport identity';
        END; $$;
    """)
    op.execute("""
        CREATE TRIGGER protect_operation BEFORE UPDATE OF tenant_id, shipment_id, ndr_id,
        authorization_id, correlation_id, kind, payload_enc, idempotency_key, expires_at
        ON tms_operation FOR EACH ROW EXECUTE FUNCTION relay_sealed()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER protect_operation ON tms_operation")
    op.execute("DROP FUNCTION relay_sealed()")

    op.drop_column("ndr", "preferred_language")
    op.drop_column("ndr", "source_id_enc")
    op.drop_column("customer", "suppressed_at")
    op.drop_index("ix_timeline", table_name="transport_event")
    op.drop_table("transport_event")
    op.drop_index(
        "uq_active_operation",
        table_name="tms_operation",
        postgresql_where=sa.text(
            "kind <> 'opt-out' AND state IN ('pending','executing','verification_required','manual_review')"
        ),
    )
    op.drop_index("ix_recovery", table_name="tms_operation")
    op.drop_table("tms_operation")
    op.drop_table("tms_scan")
    op.drop_constraint("uq_ndr_scope", "ndr", type_="unique")
