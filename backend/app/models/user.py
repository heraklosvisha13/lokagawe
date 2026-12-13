from app.models import db
from datetime import datetime

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=True)
    email = db.Column(db.String(120), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=True)
    full_name = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relasi: 1 User bisa punya banyak Event (sebagai organizer)
    events = db.relationship('Event', backref='organizer', lazy=True)
    # Relasi: 1 User bisa punya banyak Registration (sebagai attendee)
    registrations = db.relationship('Registration', backref='attendee', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>' 