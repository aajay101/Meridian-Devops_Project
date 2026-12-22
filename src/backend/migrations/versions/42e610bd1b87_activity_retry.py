"""Deduplicate retried browser events without changing historical rows."""
from alembic import op
import sqlalchemy as sa

revision = "42e610bd1b87"
down_revision = "90bd47ae21ca"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assessment_event", sa.Column("event_id", sa.String(32), nullable=True))
    op.create_unique_constraint("uq_attempt_event", "assessment_event", ["attempt_id", "event_id"])


def downgrade():
    op.drop_constraint("uq_attempt_event", "assessment_event", type_="unique")
    op.drop_column("assessment_event", "event_id")
