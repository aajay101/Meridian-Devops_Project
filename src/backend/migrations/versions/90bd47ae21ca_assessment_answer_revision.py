"""Reject stale assessment saves across sessions."""
from alembic import op
import sqlalchemy as sa

revision = "90bd47ae21ca"
down_revision = "78f070f4c10d"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assessment_attempt", sa.Column(
        "answer_revision", sa.Integer(), nullable=False, server_default=sa.text("0")
    ))


def downgrade():
    op.drop_column("assessment_attempt", "answer_revision")
