
"""Add automatic monitoring configuration."""

from alembic import op
import sqlalchemy as sa

revision = "01990ebcb434"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "services",
        sa.Column(
            "check_interval_minutes",
            sa.Integer(),
            nullable=False,
            server_default="5"
        )
    )

    op.add_column(
        "services",
        sa.Column(
            "next_check_at",
            sa.DateTime(timezone=True),
            nullable=True
        )
    )


def downgrade():
    op.drop_column("services", "next_check_at")
    op.drop_column("services", "check_interval_minutes")
