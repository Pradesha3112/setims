from flask import Blueprint, request, jsonify, session, render_template
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, login_required, current_user
from .models import db, User

auth = Blueprint('auth', __name__)

@auth.route('/login.html')
def login_page():
    return render_template('login.html')

@auth.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    name = data.get('name')
    username = data.get('email') # UI uses 'email' for the registration field too
    password = data.get('password')
    role = data.get('role')

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 400

    hashed_password = generate_password_hash(password)
    new_user = User(name=name, username=username, password=hashed_password, role=role)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({"message": "User registered successfully"}), 201

@auth.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('email') # The UI still sends this as 'email' from the login form
    password = data.get('password')
    role = data.get('role')

    # Find user by username
    user = User.query.filter_by(username=username).first()

    if not user or not check_password_hash(user.password, password):
        return jsonify({"error": "Invalid credentials"}), 401
    
    if user.role != role:
        return jsonify({"error": "Unauthorized role access"}), 403

    login_user(user)
    return jsonify({
        "message": "Logged in successfully",
        "user": {
            "id": user.id,
            "name": user.name,
            "username": user.username,
            "role": user.role
        }
    }), 200

@auth.route('/api/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Logged out successfully"}), 200

@auth.route('/api/me', methods=['GET'])
@login_required
def get_me():
    return jsonify({
        "user": {
            "id": current_user.id,
            "name": current_user.name,
            "username": current_user.username,
            "role": current_user.role
        }
    })
