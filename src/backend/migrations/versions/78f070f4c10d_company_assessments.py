"""Company assessments and persistent student results."""
from alembic import op
import sqlalchemy as sa

revision = "78f070f4c10d"
down_revision = "1ea32a95d0e1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "assessment",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("drive_id", sa.Integer, sa.ForeignKey("placement_drive.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("duration_minutes", sa.Integer, nullable=False),
        sa.Column("question_count", sa.Integer, nullable=False),
        sa.Column("passing_mark", sa.Integer),
        sa.Column("delay_minutes", sa.Integer, nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True)),
        sa.Column("ends_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assessment_expiry", "assessment", ["state", "ends_at"])
    op.create_table(
        "assessment_question",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assessment_id", sa.Integer, sa.ForeignKey("assessment.id"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("question_type", sa.String(3), nullable=False),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("options", sa.JSON, nullable=False),
        sa.Column("correct_answers", sa.JSON, nullable=False),
        sa.UniqueConstraint("assessment_id", "position"),
    )
    op.create_table(
        "assessment_attempt",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assessment_id", sa.Integer, sa.ForeignKey("assessment.id"), nullable=False, index=True),
        sa.Column("application_id", sa.Integer, sa.ForeignKey("application.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("answers", sa.JSON, nullable=False),
        sa.Column("score", sa.Integer),
        sa.Column("maximum", sa.Integer, nullable=False),
        sa.Column("percentage", sa.Float),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("focus_losses", sa.Integer, nullable=False),
        sa.Column("away", sa.Boolean, nullable=False),
    )
    op.create_table(
        "assessment_event",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("attempt_id", sa.Integer, sa.ForeignKey("assessment_attempt.id"), nullable=False, index=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT FROM assessment_attempt)")):
        raise RuntimeError("Cannot remove assessments with student attempts.")
    op.drop_table("assessment_event")
    op.drop_table("assessment_attempt")
    op.drop_table("assessment_question")
    op.drop_table("assessment")
