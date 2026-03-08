from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(120), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True) # Kept as optional for non-college users
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False) # main_admin, college_admin, teacher, student

class College(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.String(20), unique=True, nullable=False)
    college_name = db.Column(db.String(150), nullable=False)
    unique_id_password = db.Column(db.String(4), nullable=False)

class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.String(20))
    home_college = db.Column(db.String(150))

class TeacherAllocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.String(50), db.ForeignKey('teacher.teacher_id'), nullable=False)
    teacher_name = db.Column(db.String(100))
    allocated_college_id = db.Column(db.String(20))
    allocated_college = db.Column(db.String(150), nullable=False)
    allocation_date = db.Column(db.String(50))
    reporting_time = db.Column(db.String(50))
    status = db.Column(db.String(20), default='Pending') # Pending, Allocated

class HallAllocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.String(50), db.ForeignKey('teacher.teacher_id'), nullable=False)
    teacher_name = db.Column(db.String(100))
    college_id = db.Column(db.String(20))
    allocated_hall = db.Column(db.String(50), nullable=False)
    allocation_date = db.Column(db.DateTime, default=datetime.utcnow)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    register_number = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.String(20), nullable=False)
    slot_start = db.Column(db.DateTime)
    slot_end = db.Column(db.DateTime)

class Result(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    register_number = db.Column(db.String(50), db.ForeignKey('student.register_number'), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    marks = db.Column(db.Integer, nullable=False)
    grade = db.Column(db.String(5), nullable=False)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_role = db.Column(db.String(20), nullable=False) # main_admin, college_admin, teacher, student
    title = db.Column(db.String(100))
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='unread') # read, unread
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CommunityPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    author_role = db.Column(db.String(20), nullable=False)
    author_name = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(100))
    content = db.Column(db.Text, nullable=False)
    visibility_role = db.Column(db.String(50), default='all') # main_admin, college_admin, teacher, student, all, or college_id
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class TempAllocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.String(20))
    home_college = db.Column(db.String(150))
    allocated_college = db.Column(db.String(150))
    admin_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
