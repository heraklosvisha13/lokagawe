from flask import Blueprint, request, jsonify
from app.models import db
from app.models.user import User
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity

# Create Blueprint for Auth
auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    """
    Endpoint for Registering a New User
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
        description: Registration successful, returns token and user data
      400:
        description: Missing fields or invalid format
      409:
        description: Username or email already registered
    """

    data = request.get_json()

    # 1. Basic input validation
    if not data or not data.get('username') or not data.get('email') or not data.get('password') or not data.get('full_name'):
        return jsonify({"status": "error", "message": "All fields (username, email, password, full_name) are required"}), 400

    # 2. Check if username or email already exists in the database
    if User.query.filter_by(username=data['username']).first() or User.query.filter_by(email=data['email']).first():
        return jsonify({"status": "error", "message": "Username or email already registered"}), 409

    # 3. Create new user and hash the password
    new_user = User(
        username=data['username'],
        email=data['email'],
        full_name=data['full_name'],
        password_hash=generate_password_hash(data['password'])
    )

    # 4. Save to database
    db.session.add(new_user)
    db.session.commit()

    # 5. Generate JWT token for the newly registered user
    access_token = create_access_token(identity=str(new_user.id))

    return jsonify({
        "status": "success",
        "message": "Registration successful",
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
    Endpoint for User Login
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
        description: Login successful, returns JWT token
      401:
        description: Invalid username or password
    """

    data = request.get_json()

    if not data or not data.get('username') or not data.get('password'):
        return jsonify({"status": "error", "message": "Username and password are required"}), 400

    # 1. Find user by username
    user = User.query.filter_by(username=data['username']).first()

    # 2. Check if user exists AND password matches
    if not user or not check_password_hash(user.password_hash, data['password']):
        return jsonify({"status": "error", "message": "Invalid username or password"}), 401

    # 3. Generate JWT token
    access_token = create_access_token(identity=str(user.id))

    return jsonify({
        "status": "success",
        "message": "Login successful",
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
@jwt_required() # <-- Security decorator to ensure endpoint is accessed with a token
def get_me():
    """
    Endpoint to get the profile of the currently logged-in user
    ---
    tags:
      - Auth
    security:
      - Bearer: []
    responses:
      200:
        description: Successfully retrieved user data
      401:
        description: Invalid or missing token
    """
    current_user_id = int(get_jwt_identity())
    user = User.query.get(current_user_id)

    if not user:
        return jsonify({"status": "error", "message": "User not found"}), 404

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