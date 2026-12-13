from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Import model di sini agar dikenali oleh Flask-Migrate
from app.models.user import User
from app.models.event import Event
from app.models.registration import Registration