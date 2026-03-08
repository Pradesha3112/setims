import os
import pandas as pd
import random
from flask import Blueprint, request, jsonify, current_app, render_template, send_from_directory, redirect, url_for
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from .models import db, User, College, Teacher, TeacherAllocation, HallAllocation, Student, Result, Notification, CommunityPost, TempAllocation

main = Blueprint('main', __name__)

def is_admin():
    return current_user.is_authenticated and current_user.role == 'main_admin'

def is_college_admin():
    return current_user.is_authenticated and current_user.role == 'college_admin'

def is_teacher():
    return current_user.is_authenticated and current_user.role == 'teacher'

def is_student():
    return current_user.is_authenticated and current_user.role == 'student'

# Generic error response for unauthorized access
def unauthorized_response(required_role=None):
    msg = "Unauthorized access"
    if required_role:
        msg = f"Unauthorized: This action requires {required_role} privileges. Your current role is {current_user.role if current_user.is_authenticated else 'Anonymous'}."
    return jsonify({"error": msg}), 403

@main.route('/api/admin/upload-teachers', methods=['POST'])
@login_required
def upload_teachers():
    if not is_admin(): return unauthorized_response("Main Admin")
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400
    
    if file and (file.filename.endswith('.xlsx') or file.filename.endswith('.xls')):
        filename = secure_filename(file.filename)
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Clear previous temp allocations for this admin
        TempAllocation.query.filter_by(admin_id=current_user.id).delete()
        
        df = pd.read_excel(filepath)
        teachers_count = 0
        for _, row in df.iterrows():
            temp = TempAllocation(
                teacher_id=str(row['Teacher_ID']),
                name=row['Teacher_Name'],
                dob=str(row.get('Teacher_DOB', '')),
                home_college=row.get('Home_College', ''),
                admin_id=current_user.id
            )
            db.session.add(temp)
            teachers_count += 1
        
        db.session.commit()
        return jsonify({"message": "File uploaded", "count": teachers_count})
    
    return jsonify({"error": "Invalid file format"}), 400

@main.route('/api/admin/allocate-slots', methods=['POST'])
@login_required
def allocate_slots():
    if not is_admin(): return unauthorized_response("Main Admin")
    
    temp_teachers = TempAllocation.query.filter_by(admin_id=current_user.id).all()
    if not temp_teachers:
        return jsonify({"error": "No teachers uploaded"}), 400
    
    colleges = [c.college_name for c in College.query.all()]
    if not colleges:
        return jsonify({"error": "No colleges in database"}), 400
    
    # Randomize
    random.shuffle(temp_teachers)
    
    # Assign colleges evenly
    for i, teacher in enumerate(temp_teachers):
        teacher.allocated_college = colleges[i % len(colleges)]
    
    db.session.commit()
    
    # Return as list of dicts for frontend
    return jsonify([{
        "Teacher_ID": t.teacher_id,
        "Teacher_Name": t.name,
        "Teacher_DOB": t.dob,
        "allocated_college": t.allocated_college
    } for t in temp_teachers])

@main.route('/api/admin/confirm-allocation', methods=['POST'])
@login_required
def confirm_allocation():
    if not is_admin(): return unauthorized_response("Main Admin")
    
    data = request.get_json()
    allocation_date = data.get('allocation_date')
    reporting_time = data.get('reporting_time')
    
    if not allocation_date or not reporting_time:
        return jsonify({"error": "Allocation date and reporting time are required"}), 400
    
    allocations = TempAllocation.query.filter_by(admin_id=current_user.id).all()
    if not allocations or not allocations[0].allocated_college:
        return jsonify({"error": "No allocations to confirm"}), 400
    
    # Group allocations by college for admin notifications
    college_allocations = {}
    
    for item in allocations:
        # Create or update Teacher
        teacher = Teacher.query.filter_by(teacher_id=item.teacher_id).first()
        if not teacher:
            teacher = Teacher(
                teacher_id=item.teacher_id,
                name=item.name,
                dob=item.dob,
                home_college=item.home_college
            )
            db.session.add(teacher)
        
        # Get College ID
        college = College.query.filter_by(college_name=item.allocated_college).first()
        college_id = college.college_id if college else "N/A"
        
        # CLEAR PREVIOUS ALLOCATIONS FOR THIS TEACHER
        TeacherAllocation.query.filter_by(teacher_id=item.teacher_id).delete()
        
        # Save Allocation
        allocation = TeacherAllocation(
            teacher_id=item.teacher_id,
            teacher_name=item.name,
            allocated_college_id=college_id,
            allocated_college=item.allocated_college,
            allocation_date=allocation_date,
            reporting_time=reporting_time
        )
        db.session.add(allocation)
        
        # Create Teacher User Account
        username = item.teacher_id
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(
                name=item.name,
                username=username,
                password=generate_password_hash(item.name),
                role='teacher'
            )
            db.session.add(user)
            db.session.flush() # Get user.id
        
        # FIXED: Role-based Notification for Teacher - using correct field name 'receiver_role'
        msg_teacher = f"You have been allocated to {item.allocated_college} on {allocation_date} at {reporting_time}."
        db.session.add(Notification(
            receiver_role='teacher',  # Changed from 'user_role' to 'receiver_role'
            receiver_id=user.id, 
            title="Allocation Confirmed",
            message=msg_teacher
        ))
        
        # Tracking for College Admin notification
        if item.allocated_college not in college_allocations:
            college_allocations[item.allocated_college] = 0
        college_allocations[item.allocated_college] += 1

    # Role-based Notification for College Admins & Community Post
    for college_name, count in college_allocations.items():
        college = College.query.filter_by(college_name=college_name).first()
        if college:
            admin_user = User.query.filter_by(username=college.college_id).first()
            if admin_user:
                msg_admin = f"{count} teachers have been allocated to your college for {allocation_date}."
                db.session.add(Notification(
                    receiver_role='college_admin', 
                    receiver_id=admin_user.id, 
                    title="New Staff Allocated",
                    message=msg_admin
                ))
            
            # Community Post for this college
            db.session.add(CommunityPost(
                author_id=current_user.id,
                author_role='main_admin',
                author_name=current_user.name,
                title=f"Teacher Allocation: {college_name}",
                content=f"Teacher allocation for {college_name} for the {allocation_date} examination session has been completed.",
                visibility_role=college.college_id # Visible to this college admin and its teachers
            ))

    # Global Community Post
    db.session.add(CommunityPost(
        author_id=current_user.id,
        author_role='main_admin',
        author_name=current_user.name,
        title="Examination Allocation Completed",
        content=f"Teacher allocation for the {allocation_date} session has been completed across all colleges.",
        visibility_role='all'
    ))

    # Clear temp allocations
    TempAllocation.query.filter_by(admin_id=current_user.id).delete()
    db.session.commit()
    return jsonify({"message": "Allocation confirmed and notifications sent"})

@main.route('/api/admin/colleges', methods=['GET', 'POST'])
@login_required
def manage_colleges():
    if not is_admin(): return unauthorized_response("Main Admin")
    if request.method == 'POST':
        data = request.get_json()
        college_id = data['college_id']
        name = data['college_name']
        
        # Check if college already exists
        if College.query.filter_by(college_id=college_id).first():
            return jsonify({"error": "College ID already exists"}), 400
        
        # Generate random 4-digit password
        unique_password = str(random.randint(1000, 9999))
        
        # Add College
        new_college = College(
            college_id=college_id, 
            college_name=name, 
            unique_id_password=unique_password
        )
        db.session.add(new_college)
        
        # Automatically create College Admin account
        # Username = College ID, Password = Unique ID
        if not User.query.filter_by(username=college_id).first():
            hashed_pw = generate_password_hash(unique_password)
            admin_user = User(
                name=f"{name} Admin", 
                username=college_id, 
                password=hashed_pw, 
                role='college_admin'
            )
            db.session.add(admin_user)
        
        db.session.commit()
        return jsonify({
            "message": "College and Admin account created successfully",
            "password": unique_password
        }), 201
    
    colleges = College.query.all()
    return jsonify([{
        "id": c.id, 
        "college_id": c.college_id, 
        "college_name": c.college_name, 
        "unique_id_password": c.unique_id_password
    } for c in colleges])

@main.route('/api/admin/colleges/<int:id>', methods=['DELETE'])
@login_required
def delete_college(id):
    if not is_admin(): return unauthorized_response("Main Admin")
    college = College.query.get_or_404(id)
    
    # Also delete associated admin account
    admin_user = User.query.filter_by(username=college.college_id).first()
    if admin_user:
        db.session.delete(admin_user)
    
    db.session.delete(college)
    db.session.commit()
    return jsonify({"message": "College and associated Admin account deleted"})

# College Admin Routes
@main.route('/api/college/teachers', methods=['GET'])
@login_required
def get_college_teachers():
    if not is_college_admin(): return unauthorized_response("College Admin")
    college_id = current_user.username
    allocations = TeacherAllocation.query.filter_by(allocated_college_id=college_id).all()
    
    return jsonify([{
        "teacher_id": a.teacher_id,
        "teacher_name": a.teacher_name,
        "status": a.status
    } for a in allocations])

@main.route('/api/college/generate-halls', methods=['POST'])
@login_required
def generate_halls():
    if not is_college_admin(): return unauthorized_response("College Admin")
    data = request.get_json()
    from_hall = int(data.get('from_hall'))
    to_hall = int(data.get('to_hall'))
    
    if from_hall > to_hall:
        return jsonify({"error": "Invalid hall range"}), 400
        
    college_id = current_user.username
    teachers = TeacherAllocation.query.filter_by(allocated_college_id=college_id).all()
    
    if not teachers:
        return jsonify({"error": "No teachers allocated to this college"}), 400
        
    halls = [f"Hall {i}" for i in range(from_hall, to_hall + 1)]
    num_halls = len(halls)
    
    allocation_preview = []
    random_halls = halls.copy()
    random.shuffle(random_halls)
    
    for i, teacher in enumerate(teachers):
        hall_index = i % num_halls
        allocated_hall = random_halls[hall_index]
        allocation_preview.append({
            "teacher_id": teacher.teacher_id,
            "teacher_name": teacher.teacher_name,
            "allocated_hall": allocated_hall
        })
        
    return jsonify(allocation_preview)

@main.route('/api/college/send-hall-allocation', methods=['POST'])
@login_required
def send_hall_allocation():
    if not is_college_admin(): return unauthorized_response("College Admin")
    data = request.get_json()
    college_id = current_user.username
    
    for item in data:
        teacher_id = item['teacher_id']
        hall_name = item['allocated_hall']
        
        HallAllocation.query.filter_by(teacher_id=teacher_id, college_id=college_id).delete()
        
        teacher_name = item.get('teacher_name')
        if not teacher_name:
            t = Teacher.query.filter_by(teacher_id=teacher_id).first()
            teacher_name = t.name if t else "Unknown"

        new_hall_alloc = HallAllocation(
            teacher_id=teacher_id,
            teacher_name=teacher_name,
            college_id=college_id,
            allocated_hall=hall_name
        )
        db.session.add(new_hall_alloc)
        
        ta = TeacherAllocation.query.filter_by(teacher_id=teacher_id, allocated_college_id=college_id).first()
        if ta:
            ta.status = 'Allocated'
            
        teacher_user = User.query.filter_by(username=teacher_id).first()
        if teacher_user:
            db.session.add(Notification(
                receiver_role='teacher',
                receiver_id=teacher_user.id,
                title="Hall Assignment",
                message=f"You have been assigned to {hall_name} at your allocated college for the examination duty."
            ))
            
    # Community Post for the College
    college = College.query.filter_by(college_id=college_id).first()
    college_name = college.college_name if college else "the college"
    db.session.add(CommunityPost(
        author_id=current_user.id,
        author_role='college_admin',
        author_name=current_user.name,
        title=f"Hall Allocation Completed: {college_name}",
        content=f"Hall allocation for teachers at {college_name} has been completed. Please check your notifications for details.",
        visibility_role=college_id
    ))

    db.session.commit()
    return jsonify({"message": "Hall allocation sent and status updated"})

@main.route('/api/college/stats', methods=['GET'])
@login_required
def get_college_stats():
    if not is_college_admin(): return unauthorized_response("College Admin")
    college_id = current_user.username
    total_teachers = TeacherAllocation.query.filter_by(allocated_college_id=college_id).count()
    halls_assigned = HallAllocation.query.filter_by(college_id=college_id).count()
    
    # Get student count (you need to implement this based on your student model)
    total_students = Student.query.count()
    
    return jsonify({
        "total_teachers": total_teachers,
        "halls_assigned": halls_assigned,
        "results_published": 0,
        "total_students": total_students
    })

# Student Routes
@main.route('/api/student/result-slot', methods=['GET'])
@login_required
def get_student_slot():
    if not is_student(): return unauthorized_response("Student")
    
    student = Student.query.filter_by(register_number=current_user.username).first()
    if not student:
        return jsonify({"error": "Student record not found"}), 404
    
    now = datetime.utcnow()
    
    if student.slot_start and student.slot_end:
        is_active = student.slot_start <= now <= student.slot_end
        wait_time = max(0, (student.slot_start - now).total_seconds()) if not is_active else 0
        
        return jsonify({
            "slot_start": student.slot_start.isoformat(),
            "slot_end": student.slot_end.isoformat(),
            "is_active": is_active,
            "wait_time_seconds": int(wait_time)
        })
    
    return jsonify({"error": "No slot assigned"}), 404

@main.route('/api/student/results', methods=['GET'])
@login_required
def get_student_results():
    if not is_student(): return unauthorized_response("Student")
    
    results = Result.query.filter_by(register_number=current_user.username).all()
    if not results:
        return jsonify({"error": "No results found"}), 404
    
    return jsonify([{
        "subject": r.subject,
        "marks": r.marks,
        "grade": r.grade
    } for r in results])

# College Admin - Result Upload
@main.route('/api/college/upload-results', methods=['POST'])
@login_required
def upload_results():
    if not is_college_admin(): return unauthorized_response("College Admin")
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400
    
    if file and (file.filename.endswith('.xlsx') or file.filename.endswith('.xls')):
        filename = secure_filename(file.filename)
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        df = pd.read_excel(filepath)
        results_count = 0
        
        for _, row in df.iterrows():
            # Expected columns: Register_Number, Subject, Marks, Grade
            register_number = str(row['Register_Number'])
            subject = row['Subject']
            marks = int(row['Marks'])
            grade = row['Grade']
            
            # Check if student exists
            student = Student.query.filter_by(register_number=register_number).first()
            if not student:
                # Create student if not exists
                student = Student(
                    register_number=register_number,
                    name=row.get('Student_Name', 'Unknown'),
                    dob=row.get('DOB', '')
                )
                db.session.add(student)
                db.session.flush()
            
            # Add result
            result = Result(
                register_number=register_number,
                subject=subject,
                marks=marks,
                grade=grade
            )
            db.session.add(result)
            results_count += 1
            
            # Assign random slot for student (30-minute windows over 3 days)
            if not student.slot_start:
                base_date = datetime.now() + timedelta(days=1)  # Start tomorrow
                slot_minutes = random.randint(0, 3*24*60 - 30)  # Over 3 days
                slot_start = base_date + timedelta(minutes=slot_minutes)
                slot_end = slot_start + timedelta(minutes=30)
                student.slot_start = slot_start
                student.slot_end = slot_end
        
        # Create notifications for students
        for student in Student.query.all():
            if student.slot_start:
                user = User.query.filter_by(username=student.register_number).first()
                if user:
                    db.session.add(Notification(
                        receiver_id=user.id,
                        receiver_role='student',
                        title="Results Published",
                        message=f"Your results are now available. Your viewing slot is on {student.slot_start.strftime('%Y-%m-%d %H:%M')} - {student.slot_end.strftime('%H:%M')}."
                    ))
        
        db.session.commit()
        
        # Community post
        college = College.query.filter_by(college_id=current_user.username).first()
        db.session.add(CommunityPost(
            author_id=current_user.id,
            author_role='college_admin',
            author_name=current_user.name,
            title=f"Results Published - {college.college_name if college else ''}",
            content=f"Examination results have been published for {results_count} students.",
            visibility_role=current_user.username
        ))
        db.session.commit()
        
        return jsonify({"message": f"Uploaded {results_count} results successfully"}), 200
    
    return jsonify({"error": "Invalid file format"}), 400

# Teacher Routes
@main.route('/api/teacher/allocations', methods=['GET'])
@login_required
def get_teacher_allocations():
    if not is_teacher(): return unauthorized_response("Teacher")
    teacher_id = current_user.username
    allocations = HallAllocation.query.filter_by(teacher_id=teacher_id).all()
    return jsonify([{"hall": a.allocated_hall, "date": a.allocation_date.strftime("%Y-%m-%d")} for a in allocations])

@main.route('/api/teacher/dashboard-info', methods=['GET'])
@login_required
def get_teacher_dashboard_info():
    if not is_teacher(): return unauthorized_response("Teacher")
    teacher_id = current_user.username
    teacher = Teacher.query.filter_by(teacher_id=teacher_id).first()
    allocation = TeacherAllocation.query.filter_by(teacher_id=teacher_id).order_by(TeacherAllocation.id.desc()).first()
    return jsonify({
        "teacher_id": teacher_id,
        "name": teacher.name if teacher else current_user.name,
        "allocated_college": allocation.allocated_college if allocation else "Not Allocated"
    })

# Notification & Community
@main.route('/api/notifications', methods=['GET'])
@login_required
def get_notifications():
    notifications = Notification.query.filter_by(receiver_id=current_user.id).order_by(Notification.created_at.desc()).limit(10).all()
    unread_count = Notification.query.filter_by(receiver_id=current_user.id, status='unread').count()
    return jsonify({
        "notifications": [{
            "id": n.id,
            "title": n.title or "System Notification",
            "message": n.message,
            "status": n.status,
            "created_at": n.created_at.strftime("%Y-%m-%d %H:%M")
        } for n in notifications],
        "unread_count": unread_count
    })

@main.route('/api/notifications/mark-read/<int:id>', methods=['PUT'])
@login_required
def mark_notification_read(id):
    notification = Notification.query.filter_by(id=id, receiver_id=current_user.id).first_or_404()
    notification.status = 'read'
    db.session.commit()
    return jsonify({"message": "Notification marked as read"})

@main.route('/api/community/posts', methods=['GET', 'POST'])
@login_required
def community_posts():
    if request.method == 'POST':
        data = request.get_json()
        visibility = data.get('visibility_role', 'all')
        
        # If college admin, they can only post to their college or all
        if is_college_admin() and visibility not in ['all', current_user.username]:
            visibility = current_user.username

        new_post = CommunityPost(
            author_id=current_user.id,
            author_role=current_user.role,
            author_name=current_user.name,
            title=data.get('title'),
            content=data['content'],
            visibility_role=visibility
        )
        db.session.add(new_post)
        db.session.commit()
        return jsonify({"message": "Post created successfully"}), 201
    
    # Visibility Rules
    # 1. Main Admin: See all
    # 2. College Admin: See 'all', 'college_admin', and their own college_id
    # 3. Teacher: See 'all', 'teacher', and their allocated_college_id
    # 4. Student: See 'all', 'student'
    
    query = CommunityPost.query
    
    if is_admin():
        pass # No filter
    elif is_college_admin():
        query = query.filter(CommunityPost.visibility_role.in_(['all', 'college_admin', current_user.username]))
    elif is_teacher():
        # Find teacher's college
        alloc = TeacherAllocation.query.filter_by(teacher_id=current_user.username).first()
        allowed_roles = ['all', 'teacher']
        if alloc: 
            allowed_roles.append(alloc.allocated_college_id)
        query = query.filter(CommunityPost.visibility_role.in_(allowed_roles))
    elif is_student():
        query = query.filter(CommunityPost.visibility_role.in_(['all', 'student']))
    
    posts = query.order_by(CommunityPost.created_at.desc()).all()
    return jsonify([{
        "id": p.id,
        "author_name": p.author_name,
        "author_role": p.author_role,
        "title": p.title,
        "content": p.content,
        "visibility_role": p.visibility_role,
        "created_at": p.created_at.strftime("%Y-%m-%d %H:%M")
    } for p in posts])

@main.route('/api/admin/stats', methods=['GET'])
@login_required
def get_admin_stats():
    if not is_admin(): return unauthorized_response("Main Admin")
    total_colleges = College.query.count()
    total_teachers = Teacher.query.count()
    allocated_teachers = TeacherAllocation.query.distinct(TeacherAllocation.teacher_id).count()
    return jsonify({
        "total_colleges": total_colleges,
        "total_teachers": total_teachers,
        "allocated_teachers": allocated_teachers,
        "pending_teachers": max(0, total_teachers - allocated_teachers)
    })

@main.route('/api/global-search', methods=['GET'])
@login_required
def global_search():
    query = request.args.get('q', '').strip()
    if not query: return jsonify([])
    results = []
    teachers = Teacher.query.filter((Teacher.teacher_id.contains(query)) | (Teacher.name.contains(query))).limit(5).all()
    for t in teachers: 
        results.append({"type": "teacher", "id": t.teacher_id, "name": t.name, "category": "Teacher"})
    colleges = College.query.filter((College.college_id.contains(query)) | (College.college_name.contains(query))).limit(5).all()
    for c in colleges: 
        results.append({"type": "college", "id": c.college_id, "name": c.college_name, "category": "College"})
    return jsonify(results)

@main.route('/community.html')
@login_required
def community_page(): 
    return render_template('community.html')

@main.route('/profile.html')
@login_required
def profile_page(): 
    return render_template('profile.html')

@main.route('/dashboard/<role>.html')
@login_required
def dashboard(role): 
    # Role Protection: Redirect if user tries to access a dashboard that doesn't match their role
    if current_user.role != role:
        return redirect(f'/dashboard/{current_user.role}.html')
    return render_template(f'dashboard/{role}.html')

@main.route('/api/profile', methods=['GET'])
@login_required
def get_profile():
    data = {"name": current_user.name, "username": current_user.username, "role": current_user.role}
    if is_teacher():
        alloc = TeacherAllocation.query.filter_by(teacher_id=current_user.username).first()
        if alloc:
            data["allocated_college"] = alloc.allocated_college
            data["allocation_date"] = alloc.allocation_date
    elif is_college_admin():
        college = College.query.filter_by(college_id=current_user.username).first()
        if college:
            data["college_name"] = college.college_name
    return jsonify(data)

@main.route('/api/profile/update', methods=['POST'])
@login_required
def update_profile():
    data = request.get_json()
    current_user.name = data.get('name')
    db.session.commit()
    return jsonify({"message": "Profile updated successfully"})