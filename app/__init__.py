import os
from flask import Flask, send_from_directory
from flask_login import LoginManager
from flask_cors import CORS
from .models import db, User

def create_app():
    app = Flask(__name__, static_folder='static', template_folder='templates')
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///setims.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../uploads')

    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])

    db.init_app(app)
    CORS(app)

    login_manager = LoginManager()
    login_manager.login_view = 'auth.login_page'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register Blueprints
    from .auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint)

    from .main import main as main_blueprint
    app.register_blueprint(main_blueprint)

    # Serve static files and templates
    @app.route('/')
    def index():
        from flask import render_template
        return render_template('index.html')

    @app.route('/<path:path>')
    def serve_static(path):
        # First check if the path exists in templates
        template_path = os.path.join(app.template_folder, path)
        if os.path.exists(template_path):
            from flask import render_template
            return render_template(path)
        return send_from_directory('static', path)

    with app.app_context():
        db.create_all()

    return app
