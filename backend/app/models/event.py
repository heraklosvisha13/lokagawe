from app.models import db
from datetime import datetime

class Event(db.Model):
    __tablename__ = 'events'

    id = db.Column(db.Integer, primary_key=True)
    organizer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    location = db.Column(db.String(200), nullable=True)
    starts_at = db.Column(db.DateTime, nullable=False)
    ends_at = db.Column(db.DateTime, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Numeric(10, 2), default=0.00)
    banner_url = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(20), default='published') # draft, published, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relasi ke registrations
    registrations = db.relationship('Registration', backref='event', lazy=True)

    def __repr__(self):
        return f'<Event {self.title}>'