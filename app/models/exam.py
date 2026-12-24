from datetime import UTC, datetime

from app.extensions import db


class Exam(db.Model):
    """Represents a multiple-choice exam configuration."""

    __tablename__ = "exams"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(120), nullable=False, default="")
    class_id = db.Column(db.Integer, db.ForeignKey("classrooms.id"), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    template_code = db.Column(db.String(50), nullable=False, default="sheet_50q")
    total_questions = db.Column(db.Integer, nullable=False, default=50)
    max_score = db.Column(db.Float, nullable=False, default=10.0)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    classroom = db.relationship("Classroom", back_populates="exams")
    answer_keys = db.relationship(
        "AnswerKey", back_populates="exam", cascade="all, delete-orphan"
    )
    submissions = db.relationship(
        "Submission", back_populates="exam", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "subject": self.subject,
            "class_id": self.class_id,
            "class_name": self.classroom.name if self.classroom else "",
            "template_code": self.template_code,
            "total_questions": self.total_questions,
            "max_score": self.max_score,
            "created_at": self.created_at.isoformat(),
        }


class AnswerKey(db.Model):
    """Stores the official answer key for a specific paper code in an exam."""

    __tablename__ = "answer_keys"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "paper_code", name="uq_exam_paper_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False)
    paper_code = db.Column(db.String(50), nullable=False, default="DEFAULT")
    answers_json = db.Column(db.JSON, nullable=False, default=dict)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    exam = db.relationship("Exam", back_populates="answer_keys")

    def to_dict(self):
        return {
            "id": self.id,
            "exam_id": self.exam_id,
            "paper_code": self.paper_code,
            "answers": self.answers_json,
            "updated_at": self.updated_at.isoformat(),
        }
