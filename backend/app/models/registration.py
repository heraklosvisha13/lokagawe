from app.models import db
from datetime import datetime

class Registration(db.Model):
    __tablename__ = 'registrations'

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    ticket_code = db.Column(db.String(20), unique=True, nullable=False)
    status = db.Column(db.String(20), default='confirmed') # confirmed, cancelled, checked_in
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    checked_in_at = db.Column(db.DateTime, nullable=True)

    # UNIQUE CONSTRAINT: 1 user cuma bisa daftar 1x di event yang sama
    __table_args__ = (
        db.UniqueConstraint('event_id', 'user_id', name='unique_event_user'),
    )

    def __repr__(self):
        return f'<Registration {self.ticket_code}>'