"""Legacy exams retain their shared window. NULL deadlines use that window.

Existing drafts need a date before publication. All review lists start empty.
"""
from alembic import op
import sqlalchemy as sa

revision = "b146ff39ad72"
down_revision = "42e610bd1b87"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assessment", sa.Column("scheduled_date", sa.Date()))
    op.add_column("assessment_attempt", sa.Column("deadline", sa.DateTime(timezone=True)))
    op.create_index("ix_assessment_attempt_deadline", "assessment_attempt", ["deadline"])
    op.add_column("assessment_attempt", sa.Column("marked", sa.JSON(), nullable=False,
                                                   server_default=sa.text("'[]'")))


def downgrade():
    op.drop_column("assessment_attempt", "marked")
    op.drop_index("ix_assessment_attempt_deadline", table_name="assessment_attempt")
    op.drop_column("assessment_attempt", "deadline")
    op.drop_column("assessment", "scheduled_date")
