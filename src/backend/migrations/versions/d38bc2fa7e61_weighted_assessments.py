"""Weight questions without regrading existing submissions."""
from alembic import op
import sqlalchemy as sa

revision = "d38bc2fa7e61"
down_revision = "b146ff39ad72"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assessment_question", sa.Column(
        "marks", sa.Numeric(14, 4), nullable=False, server_default=sa.text("1")))
    op.create_check_constraint("ck_question_marks_nonnegative", "assessment_question", "marks >= 0")
    op.add_column("assessment", sa.Column("maximum", sa.Numeric(14, 4)))
    # All legacy questions were worth exactly one mark.
    op.execute("UPDATE assessment SET maximum = question_count")
    op.alter_column("assessment", "maximum", nullable=False)
    op.alter_column("assessment", "passing_mark", type_=sa.Numeric(14, 4))
    op.alter_column("assessment_attempt", "score", type_=sa.Numeric(14, 4))
    op.alter_column("assessment_attempt", "maximum", type_=sa.Numeric(14, 4))
    op.alter_column("assessment_attempt", "percentage", type_=sa.Numeric(5, 2))


def downgrade():
    # The previous schema cannot represent weights or fractional results.
    if op.get_bind().scalar(sa.text("""
        SELECT EXISTS (SELECT 1 FROM assessment_question WHERE marks <> 1)
            OR EXISTS (SELECT 1 FROM assessment WHERE passing_mark <> trunc(passing_mark))
            OR EXISTS (SELECT 1 FROM assessment_attempt WHERE score <> trunc(score))
    """)):
        raise RuntimeError("Downgrade would lose question weights or fractional marks.")
    op.alter_column("assessment_attempt", "percentage", type_=sa.Float())
    op.alter_column("assessment_attempt", "maximum", type_=sa.Integer())
    op.alter_column("assessment_attempt", "score", type_=sa.Integer())
    op.alter_column("assessment", "passing_mark", type_=sa.Integer())
    op.drop_column("assessment", "maximum")
    op.drop_constraint("ck_question_marks_nonnegative", "assessment_question", type_="check")
    op.drop_column("assessment_question", "marks")
