from datetime import UTC, datetime

from app.extensions import db


class Classroom(db.Model):
    """Represents a school class / cohort."""

    __tablename__ = "classrooms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    academic_year = db.Column(db.String(30), nullable=False, default="2026-2027")
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    students = db.relationship(
        "Student", back_populates="classroom", cascade="all, delete-orphan"
    )
    exams = db.relationship("Exam", back_populates="classroom")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "academic_year": self.academic_year,
            "student_count": len(self.students),
        }


class Student(db.Model):
    """Student roster entry used to auto-match SBD from OMR sheets."""

    __tablename__ = "students"
    __table_args__ = (
        db.UniqueConstraint("class_id", "student_code", name="uq_class_student_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classrooms.id"), nullable=False)
    student_code = db.Column(db.String(50), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False, default="")

    classroom = db.relationship("Classroom", back_populates="students")

    def to_dict(self):
        return {
            "id": self.id,
            "class_id": self.class_id,
            "student_code": self.student_code,
            "full_name": self.full_name,
            "email": self.email,
        }
