from flask import Blueprint, request, jsonify
from app.models import db
from app.models.user import User
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity

# Membuat Blueprint untuk Auth
auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():

    """
    Endpoint untuk Register User Baru
    ---
    tags:
      - Auth
    parameters:
      - name: body
        in: body
        required: true
        schema:
          id: RegisterSchema
          required:
            - username
            - email
            - full_name
            - password
          properties:
            username:
              type: string
              example: budi
            email:
              type: string
              example: budi@example.com
            full_name:
              type: string
              example: Budi Santoso
            password:
              type: string
              example: rahasia123
    responses:
      201:
        description: Registrasi berhasil, mengembalikan token dan data user
      400:
        description: Ada field yang kosong atau format tidak valid
      409:
        description: Username atau email sudah terdaftar
    """

    data = request.get_json()

    # 1. Validasi input sederhana
    if not data or not data.get('username') or not data.get('email') or not data.get('password') or not data.get('full_name'):
        return jsonify({"status": "error", "message": "Semua field (username, email, password, full_name) wajib diisi"}), 400

    # 2. Cek apakah username atau email sudah ada di database
    if User.query.filter_by(username=data['username']).first() or User.query.filter_by(email=data['email']).first():
        return jsonify({"status": "error", "message": "Username atau email sudah terdaftar"}), 409

    # 3. Buat user baru dan hash password-nya
    new_user = User(
        username=data['username'],
        email=data['email'],
        full_name=data['full_name'],
        password_hash=generate_password_hash(data['password'])
    )

    # 4. Simpan ke database
    db.session.add(new_user)
    db.session.commit()

    # 5. Buat token JWT untuk user yang baru daftar
    access_token = create_access_token(identity=str(new_user.id))

    return jsonify({
        "status": "success",
        "message": "Registrasi berhasil",
        "data": {
            "token": access_token,
            "user": {
                "id": new_user.id,
                "username": new_user.username,
                "email": new_user.email,
                "full_name": new_user.full_name
            }
        }
    }), 201


@auth_bp.route('/login', methods=['POST'])
def login():

    """
    Endpoint untuk Login User
    ---
    tags:
      - Auth
    parameters:
      - name: body
        in: body
        required: true
        schema:
          id: LoginSchema
          required:
            - username
            - password
          properties:
            username:
              type: string
              example: budi
            password:
              type: string
              example: rahasia123
    responses:
      200:
        description: Login berhasil, mengembalikan token JWT
      401:
        description: Username atau password salah
    """

    data = request.get_json()

    if not data or not data.get('username') or not data.get('password'):
        return jsonify({"status": "error", "message": "Username dan password wajib diisi"}), 400

    # 1. Cari user berdasarkan username
    user = User.query.filter_by(username=data['username']).first()

    # 2. Cek apakah user ada DAN password-nya cocok
    if not user or not check_password_hash(user.password_hash, data['password']):
        return jsonify({"status": "error", "message": "Username atau password salah"}), 401

    # 3. Buat token JWT
    access_token = create_access_token(identity=str(user.id))

    return jsonify({
        "status": "success",
        "message": "Login berhasil",
        "data": {
            "token": access_token,
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name
            }
        }
    }), 200


@auth_bp.route('/me', methods=['GET'])
@jwt_required() # <-- Ini pengaman agar endpoint hanya bisa diakses jika bawa token
def get_me():
    current_user_id = int(get_jwt_identity())
    user = User.query.get(current_user_id)

    if not user:
        return jsonify({"status": "error", "message": "User tidak ditemukan"}), 404

    return jsonify({
        "status": "success",
        "data": {
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name
            }
        }
    }), 200