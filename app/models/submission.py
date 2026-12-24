from datetime import UTC, datetime

from app.extensions import db


class Submission(db.Model):
    """Represents a single graded student submission (OMR sheet or CSV row)."""

    __tablename__ = "submissions"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=True)
    source_type = db.Column(db.String(20), nullable=False, default="OMR_IMAGE")
    student_code = db.Column(db.String(80), nullable=False, default="")
    student_name = db.Column(db.String(150), nullable=False, default="")
    paper_code = db.Column(db.String(50), nullable=False, default="DEFAULT")
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    score = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(20), nullable=False, default="OK")
    flags_json = db.Column(db.JSON, nullable=False, default=list)
    original_image_path = db.Column(db.String(500), nullable=True)
    overlay_image_path = db.Column(db.String(500), nullable=True)
    graded_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    exam = db.relationship("Exam", back_populates="submissions")
    answers = db.relationship(
        "SubmissionAnswer",
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="SubmissionAnswer.question_no",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "exam_id": self.exam_id,
            "source_type": self.source_type,
            "student_code": self.student_code,
            "student_name": self.student_name,
            "paper_code": self.paper_code,
            "correct_count": self.correct_count,
            "score": self.score,
            "status": self.status,
            "flags": self.flags_json or [],
            "original_image_path": self.original_image_path,
            "overlay_image_path": self.overlay_image_path,
            "graded_at": self.graded_at.isoformat(),
        }


class SubmissionAnswer(db.Model):
    """Stores per-question detected/imported answer and grading outcome."""

    __tablename__ = "submission_answers"

    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(
        db.Integer, db.ForeignKey("submissions.id"), nullable=False
    )
    question_no = db.Column(db.Integer, nullable=False)
    selected_option = db.Column(db.String(10), nullable=False, default="BLANK")
    correct_option = db.Column(db.String(10), nullable=False, default="")
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    confidence_status = db.Column(db.String(15), nullable=False, default="CLEAR")
    fill_ratio = db.Column(db.Float, nullable=False, default=0.0)

    submission = db.relationship("Submission", back_populates="answers")

    def to_dict(self):
        return {
            "question_no": self.question_no,
            "selected_option": self.selected_option,
            "correct_option": self.correct_option,
            "is_correct": self.is_correct,
            "confidence_status": self.confidence_status,
            "fill_ratio": round(self.fill_ratio, 3),
        }
