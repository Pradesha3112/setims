from app import create_app
from app.models import db, User, College
from werkzeug.security import generate_password_hash

app = create_app()

def seed_data():
    with app.app_context():
        # Drop all tables and recreate to apply schema changes
        db.drop_all()
        db.create_all()
        
        # Create Main Admin
        if not User.query.filter_by(username='admin@setims.com').first():
            main_admin = User(
                name='Main Admin',
                username='admin@setims.com',
                email='admin@setims.com',
                password=generate_password_hash('admin123'),
                role='main_admin'
            )
            db.session.add(main_admin)
            print("Main Admin created: admin@setims.com / admin123")

        # Create Colleges and Admins
        colleges = [
            ('C101', 'Alpha Engineering College', '4837'),
            ('C102', 'Beta Arts College', '7261'),
            ('C103', 'Gamma Science College', '9142')
        ]
        for cid, name, pwd in colleges:
            if not College.query.filter_by(college_id=cid).first():
                c = College(college_id=cid, college_name=name, unique_id_password=pwd)
                db.session.add(c)
                
                # Also create College Admin account
                if not User.query.filter_by(username=cid).first():
                    admin = User(
                        name=f"{name} Admin",
                        username=cid,
                        password=generate_password_hash(pwd),
                        role='college_admin'
                    )
                    db.session.add(admin)
        
        db.session.commit()
        print("Seeding complete!")

if __name__ == '__main__':
    seed_data()
