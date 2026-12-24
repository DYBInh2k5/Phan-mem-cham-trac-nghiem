from datetime import UTC, datetime

from app.extensions import db


class AuditLog(db.Model):
    """Tracks manual edits, deletions, and grading actions for transparency."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_email = db.Column(db.String(150), nullable=False, default="system")
    action = db.Column(db.String(60), nullable=False)
    target_type = db.Column(db.String(50), nullable=False)
    target_id = db.Column(db.String(50), nullable=False)
    details_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_email": self.user_email,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "details": self.details_json,
            "created_at": self.created_at.isoformat(),
        }
