from app import create_app
from app.models import db, College

app = create_app()
with app.app_context():
    colleges = College.query.all()
    print(f"Total colleges: {len(colleges)}")
    for c in colleges:
        print(f"- {c.college_name}")
