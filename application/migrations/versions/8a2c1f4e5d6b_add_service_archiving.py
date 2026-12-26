"""Add service archiving."""

from alembic import op
import sqlalchemy as sa

revision = "8a2c1f4e5d6b"
down_revision = "01990ebcb434"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "services",
        sa.Column(
            "is_archived",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false()
        )
    )


def downgrade():
    op.drop_column("services", "is_archived")
