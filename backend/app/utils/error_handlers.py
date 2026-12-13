from flask import jsonify
from werkzeug.exceptions import HTTPException

def register_error_handlers(app):
    
    # Menangkap semua error HTTP (400, 401, 403, 404, 405, dll)
    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        return jsonify({
            "status": "error",
            "message": e.description,
            "errors": {"code": e.code}
        }), e.code

    # Menangkap error sistem / database (500 Internal Server Error)
    @app.errorhandler(Exception)
    def handle_exception(e):
        # (Opsional) Di tahap production nanti, error asli bisa dicatat ke file log
        # print(f"Server Error: {str(e)}") 
        
        return jsonify({
            "status": "error",
            "message": "Terjadi kesalahan pada server. Silakan hubungi admin.",
            "errors": {"code": 500}
        }), 500