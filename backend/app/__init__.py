from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from app.models import db
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flasgger import Swagger

# import blueprint auth
from app.routes.auth import auth_bp
from app.routes.event import events_bp
from app.routes.registration import registrations_bp
from app.utils.error_handlers import register_error_handlers

migrate = Migrate()
jwt = JWTManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Setup CORS (nanti disesuaikan untuk frontend)
    CORS(app)

    # Setup SWAGGER
    swagger_config = {
        "headers": [],
        "specs": [
            {
                "endpoint": 'apispec',
                "route": '/apispec.json',
                "rule_filter": lambda rule: True,  # semua route didokumentasikan
                "model_filter": lambda tag: True,
            }
        ],
        "static_url_path": "/flasgger_static",
        "swagger_ui": True,
        "specs_route": "/apidocs/", # URL untuk mengakses Swagger
        "securityDefinitions": {
            "Bearer": {
                "type": "apiKey",
                "name": "Authorization",
                "in": "header",
                "description": "Format: Bearer <token>"
            }
        }
    }
    Swagger(app, config=swagger_config)

    # Init Database
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    # Daftarkan error handlers
    register_error_handlers(app)

    # Daftarkan blueprint dengan prefix /auth
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(events_bp, url_prefix='/events')
    app.register_blueprint(registrations_bp, url_prefix='/')

    # Route dasar untuk test (bisa dihapus nanti)
    @app.route('/')
    def index():
        return jsonify({"message": "Selamat datang di API LokaGawe!"}), 200

    return app