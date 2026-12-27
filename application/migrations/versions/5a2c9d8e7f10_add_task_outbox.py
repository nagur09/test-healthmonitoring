"""Add durable task outbox."""

from alembic import op
import sqlalchemy as sa


revision = "5a2c9d8e7f10"
down_revision = "8a2c1f4e5d6b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "task_outbox",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("task_name", sa.String(200), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False, unique=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="pending"
        ),
        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
            server_default="0"
        ),
        sa.Column("locked_until", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(1000)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False
        )
    )
    op.create_index(
        "ix_task_outbox_status_locked_until",
        "task_outbox",
        ["status", "locked_until"]
    )


def downgrade():
    op.drop_index(
        "ix_task_outbox_status_locked_until",
        table_name="task_outbox"
    )
    op.drop_table("task_outbox")
