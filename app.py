from flask import Flask, render_template, session, redirect, url_for, request, g, jsonify
import os
import mysql.connector
from mysql.connector import IntegrityError
from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)

# Database configuration 
DB_CONFIG = {
    'host': os.environ.get('MYSQL_HOST', 'localhost'),
    'user': os.environ.get('MYSQL_USER', 'Chaitanya'),
    'password': os.environ.get('MYSQL_PASSWORD', 'test'),
    'database':os.environ.get('MYSQL_DB', 'exam_result_system'),
    'charset': 'utf8mb4'
}

app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'exam-result-system-secret-key-2025')

# ---------------------------------------------------------------------------
# Helper: get_db / connection management
# - Uses flask.g to store a per-request MySQL connection.
# - Remember to close the connection in teardown.
# ---------------------------------------------------------------------------

def get_db():
    db = g.get('db')
    if db is None:
        db = mysql.connector.connect(**DB_CONFIG)
        g.db = db
    return db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass

@app.route('/')
# Activated when a user navigates to the root URL.
# Shows the login page with a form where the user enters their roll number.
def index():
    # Render the login page
    return render_template('login.html')


@app.route('/login', methods=['POST'])
# Activated when the login form is submitted (POST).
def login():
    data = request.form
    roll_no = (data.get('roll_no') or '').strip()

    # If roll number is missing, send user back to login
    if not roll_no:
        return redirect(url_for('index'))

    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT roll_no, name, role FROM users WHERE roll_no = %s", (roll_no,))
        user = cursor.fetchone()
    finally:
        cursor.close()

    # If no user found, redirect back to login
    if not user:
        return redirect(url_for('index'))

    # Set session and redirect based on role
    session['user'] = {'roll_no': user['roll_no'], 'role': user['role'], 'name': user.get('name')}

    if user['role'] == 'Admin':
        redirect_url = url_for('admin_dashboard')
    elif user['role'] == 'Faculty':
        redirect_url = url_for('faculty_dashboard')
    else:
        redirect_url = url_for('student_dashboard')

    return redirect(redirect_url)

@app.route('/admin')
# Activated when an authenticated Admin visits the admin dashboard (GET).
# Shows admin links to manage students, faculty, subjects, etc.
def admin_dashboard():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    admin_name = user.get('name')
    # Render admin dashboard template and pass the logged-in admin name
    return render_template('Admin_dashboard.html', admin_name=admin_name)

@app.route('/faculty')
# Activated when a logged-in Faculty user opens their dashboard (GET).
# The view fetches subjects assigned to the faculty and renders them.
def faculty_dashboard():
    user = session.get('user')
    if not user or user.get('role') != 'Faculty':
        return redirect(url_for('index'))
    faculty_roll = user.get('roll_no')
    # debug: print('DEBUG faculty_roll:', faculty_roll)
    subjects = get_faculty_subjects(faculty_roll)
    # render the existing template file (your template is named "Faculty_dashboard.html")
    # Pass the list of subjects assigned to this faculty
    return render_template('Faculty_dashboard.html', faculty_name=user.get('name'), subjects=subjects)

def get_student_marks(student_roll_no):
    # Helper: fetch all subjects and marks for a student
    # Returns a list of dicts: {subject_id, subject_name, marks}
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.id AS subject_id, s.name AS subject_name, u.name AS faculty_name, ss.marks
            FROM subject_students ss
            JOIN subjects s ON ss.subject_id = s.id
            JOIN users u ON s.faculty_roll_no = u.roll_no
            WHERE ss.student_roll_no = %s
            ORDER BY s.name
        """, (student_roll_no,))
        return cursor.fetchall()
    finally:
        cursor.close()

@app.route('/student')
# Activated when a logged-in Student visits their dashboard (GET).
# Displays the student's marks and computed CGPA.
def student_dashboard():
    user = session.get('user')
    if not user or user.get('role') != 'Student':
        return redirect(url_for('index'))
    roll_no = user.get('roll_no')
    student_name = user.get('name')
    subjects = get_student_marks(roll_no)

    # compute CGPA: average of available marks scaled to 10 (marks assumed out of 100)
    marks_list = [row['marks'] for row in subjects if row.get('marks') is not None]
    if marks_list:
        avg_marks = sum(marks_list) / len(marks_list)
        cgpa = round(avg_marks / 10, 2)  # CGPA on 10-scale
    else:
        cgpa = None

    return render_template('student_dashboard.html', student_name=student_name, subjects=subjects, cgpa=cgpa)

@app.route('/logout')
# Activated when the user clicks Logout (GET).
# Clears the session and redirects to the login page.
def logout():
    # Clear the user session and return to login
    session.pop('user', None)
    return redirect(url_for('index'))

# for getting student_list and Faculty_list
def get_users_by_role(role):
    # Helper: return list of users filtered by role
    # Each item is a dict with keys: roll_no, name, role
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT roll_no, name, role FROM users WHERE role = %s", (role,))
        return cursor.fetchall()
    finally:
        cursor.close()

@app.route('/admin/students')
# Activated when Admin requests the students list (GET).
# Renders a page showing all users with role 'Student'.
def admin_students():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    students = get_users_by_role('Student')
    # Render students list view for admin
    return render_template('students_list.html', admin_name=user.get('name'), students=students)

@app.route('/admin/faculty')
# Activated when Admin requests the faculty list (GET).
# Renders a page showing all users with role 'Faculty'.
def admin_faculty():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    faculty = get_users_by_role('Faculty')
    # Render faculty list view for admin
    return render_template('faculty_list.html', admin_name=user.get('name'), faculty=faculty)

# Adding and Delecting students and faculty
def add_user_to_db(roll_no, name, role):
    # Helper: insert a new user (student or faculty) into users table
    # Returns (True, None) on success, or (False, error_message) on failure
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (roll_no, name, role) VALUES (%s, %s, %s)",
            (roll_no, name, role)
        )
        db.commit()
        return True, None
    except IntegrityError as e:
        db.rollback()
        return False, "Duplicate roll_no"
    except Exception as e:
        db.rollback()
        return False, str(e)
    finally:
        cursor.close()

@app.route('/admin/add_student', methods=['GET', 'POST'])
# Activated when Admin opens the Add Student page (GET) or
# submits the Add Student form (POST).
def admin_add_student():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    # Handle form POST to add a student, otherwise render the form
    if request.method == 'POST':
        roll_no = (request.form.get('roll_no') or '').strip()
        name = (request.form.get('name') or '').strip()
        if not roll_no or not name:
            return redirect(url_for('admin_students') + '?error=missing')
        ok, err = add_user_to_db(roll_no, name, 'Student')
        return redirect(url_for('admin_students') + ('?error=' + err if not ok else '?ok=added'))
    # GET
    return render_template('add_student.html', admin_name=user.get('name'))

@app.route('/admin/add_faculty', methods=['GET', 'POST'])
# Activated when Admin opens the Add Faculty page (GET) or
# submits the Add Faculty form (POST).
def admin_add_faculty():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    # Handle form POST to add a faculty, otherwise render the form
    if request.method == 'POST':
        roll_no = (request.form.get('roll_no') or '').strip()
        name = (request.form.get('name') or '').strip()
        if not roll_no or not name:
            return redirect(url_for('admin_faculty') + '?error=missing')
        ok, err = add_user_to_db(roll_no, name, 'Faculty')
        return redirect(url_for('admin_faculty') + ('?error=' + err if not ok else '?ok=added'))
    return render_template('add_faculty.html', admin_name=user.get('name'))

@app.route('/admin/delete_user', methods=['POST'])
# Activated when Admin submits a delete-user form (POST).
# Expects 'roll_no' and 'role' in the form to remove the user.
def admin_delete_user():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    roll_no = (request.form.get('roll_no') or '').strip()
    role = (request.form.get('role') or '').strip()
    if not roll_no or not role:
        return redirect(url_for('admin_dashboard'))
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM users WHERE roll_no = %s AND role = %s", (roll_no, role))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        cursor.close()
    # redirect back to the relevant list
    if role == 'Student':
        return redirect(url_for('admin_students'))
    return redirect(url_for('admin_faculty'))

# Adding and Delecting subjects
def get_subjects():
    # Helper: fetch all subjects with optional faculty name
    # Returns list of dicts: id, name, faculty_roll_no, faculty_name
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.id, s.name, s.faculty_roll_no, u.name AS faculty_name
            FROM subjects s
            LEFT JOIN users u ON s.faculty_roll_no = u.roll_no
            ORDER BY s.id DESC
        """)
        return cursor.fetchall()
    finally:
        cursor.close()

def add_subject_to_db(name, faculty_roll_no):
    # Helper: insert a new subject and optionally assign faculty
    # Returns (True, None) on success or (False, error_message)
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "INSERT INTO subjects (name, faculty_roll_no) VALUES (%s, %s)",
            (name, faculty_roll_no if faculty_roll_no else None)
        )
        db.commit()
        return True, None
    except IntegrityError as e:
        db.rollback()
        return False, "Duplicate subject name"
    except Exception as e:
        db.rollback()
        return False, str(e)
    finally:
        cursor.close()

@app.route('/admin/subjects')
# Activated when Admin requests the subjects list (GET).
# Shows all subjects with assigned faculty if any.
def admin_subjects():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    # List all subjects for admin
    subjects = get_subjects()
    return render_template('subjects_list.html', admin_name=user.get('name'), subjects=subjects)

@app.route('/admin/add_subject', methods=['GET', 'POST'])
# Activated when Admin opens Add Subject (GET) or submits the form (POST).
def admin_add_subject():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    # Handle add-subject form POST
    if request.method == 'POST':
        # read the subject name (not "code") and faculty roll no
        name = (request.form.get('name') or '').strip()
        faculty_roll_no = (request.form.get('faculty_roll_no') or '').strip() or None
        if not name:
            return redirect(url_for('admin_subjects') + '?error=missing')
        ok, err = add_subject_to_db(name, faculty_roll_no)
        return redirect(url_for('admin_subjects') + ('?error=' + err if not ok else '?ok=added'))
    # GET: need faculty list for dropdown
    faculty = get_users_by_role('Faculty')
    return render_template('add_subject.html', admin_name=user.get('name'), faculty=faculty)

@app.route('/admin/delete_subject', methods=['POST'])
# Activated when Admin submits a delete-subject form (POST) with subject id.
def admin_delete_subject():
    user = session.get('user')
    if not user or user.get('role') != 'Admin':
        return redirect(url_for('index'))
    sid = request.form.get('id')
    if not sid:
        return redirect(url_for('admin_subjects'))
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM subjects WHERE id = %s", (sid,))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        cursor.close()
    return redirect(url_for('admin_subjects'))


# code for faculty dashboard
# contains subjects 
# Adding and removing students to the subjects
# giving marks to the students
def get_faculty_subjects(faculty_roll_no):
    # Helper: fetch subjects assigned to a particular faculty (by roll_no)
    # Returns list of dicts with id and name
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name FROM subjects WHERE faculty_roll_no = %s ORDER BY name", (faculty_roll_no,))
        return cursor.fetchall()
    finally:
        cursor.close()

def get_subject_students(subject_id):
    # Helper: fetch students enrolled in a subject along with their marks
    # Returns list of dicts: student_roll_no, marks, student_name
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT ss.student_roll_no, ss.marks, u.name AS student_name
            FROM subject_students ss
            JOIN users u ON u.roll_no = ss.student_roll_no
            WHERE ss.subject_id = %s
            ORDER BY u.name
        """, (subject_id,))
        return cursor.fetchall()
    finally:
        cursor.close()

def get_students_not_in_subject(subject_id):
    # Helper: list students who are not yet enrolled in the given subject
    # Useful to populate the "add student to subject" dropdown
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT u.roll_no, u.name
            FROM users u
            WHERE u.role = 'Student'
              AND u.roll_no NOT IN (SELECT student_roll_no FROM subject_students WHERE subject_id = %s)
            ORDER BY u.name
        """, (subject_id,))
        return cursor.fetchall()
    finally:
        cursor.close()

def add_student_to_subject(subject_id, student_roll_no):
    # Helper: enroll a student into a subject (inserts into subject_students)
    # Returns (True, None) on success or (False, error_message)
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("INSERT INTO subject_students (subject_id, student_roll_no) VALUES (%s, %s)",
                       (subject_id, student_roll_no))
        db.commit()
        return True, None
    except IntegrityError:
        db.rollback()
        return False, "Student already added"
    except Exception as e:
        db.rollback()
        return False, str(e)
    finally:
        cursor.close()

def update_student_mark(subject_id, student_roll_no, marks):
    # Helper: update marks for a student in a subject
    # marks may be None to clear the value
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("UPDATE subject_students SET marks=%s WHERE subject_id=%s AND student_roll_no=%s",
                       (marks, subject_id, student_roll_no))
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        cursor.close()

def remove_student_from_subject(subject_id, student_roll_no):
    # Helper: remove a student from a subject (delete enrollment row)
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM subject_students WHERE subject_id=%s AND student_roll_no=%s",
                       (subject_id, student_roll_no))
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        cursor.close()

@app.route('/faculty/subjects')
# Activated when Faculty visits the page that lists their assigned subjects (GET).
def faculty_subjects():
    user = session.get('user')
    if not user or user.get('role') != 'Faculty':
        return redirect(url_for('index'))
    faculty_roll = user.get('roll_no')
    subjects = get_faculty_subjects(faculty_roll)
    # Render faculty dashboard with their assigned subjects
    return render_template('Faculty_dashboard.html', faculty_name=user.get('name'), subjects=subjects)

@app.route('/faculty/subject/<int:subject_id>')
# Activated when Faculty opens a specific subject management page (GET).
# Shows enrolled students, their marks, and form to add/remove students.
def faculty_subject_detail(subject_id):
    user = session.get('user')
    if not user or user.get('role') != 'Faculty':
        return redirect(url_for('index'))
    faculty_roll = user.get('roll_no')
    # verify subject belongs to this faculty
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, faculty_roll_no FROM subjects WHERE id = %s", (subject_id,))
        subject = cursor.fetchone()
    finally:
        cursor.close()
    if not subject or subject.get('faculty_roll_no') != faculty_roll:
        return redirect(url_for('faculty_subjects'))
    enrolled = get_subject_students(subject_id)
    available_students = get_students_not_in_subject(subject_id)
    # Render page where faculty can manage enrolled students and marks
    return render_template('faculty_subject.html', subject=subject, enrolled=enrolled, available_students=available_students, faculty_name=user.get('name'))

@app.route('/faculty/subject/<int:subject_id>/add_student', methods=['POST'])
# Activated when Faculty submits the add-student-to-subject form (POST).
def faculty_add_student(subject_id):
    user = session.get('user')
    if not user or user.get('role') != 'Faculty':
        return redirect(url_for('index'))
    student_roll = (request.form.get('student_roll_no') or '').strip()
    if not student_roll:
        return redirect(url_for('faculty_subject_detail', subject_id=subject_id))
    add_student_to_subject(subject_id, student_roll)
    return redirect(url_for('faculty_subject_detail', subject_id=subject_id))

@app.route('/faculty/subject/<int:subject_id>/update_mark', methods=['POST'])
# Activated when Faculty submits the update-marks form for a student (POST).
def faculty_update_mark_route(subject_id):
    user = session.get('user')
    if not user or user.get('role') != 'Faculty':
        return redirect(url_for('index'))
    student_roll = (request.form.get('student_roll_no') or '').strip()
    marks = request.form.get('marks')
    try:
        marks_val = int(marks) if marks is not None and marks != '' else None
    except ValueError:
        marks_val = None
    update_student_mark(subject_id, student_roll, marks_val)
    return redirect(url_for('faculty_subject_detail', subject_id=subject_id))

@app.route('/faculty/subject/<int:subject_id>/remove_student', methods=['POST'])
# Activated when Faculty removes a student from the subject (POST).
def faculty_remove_student(subject_id):
    user = session.get('user')
    if not user or user.get('role') != 'Faculty':
        return redirect(url_for('index'))
    student_roll = (request.form.get('student_roll_no') or '').strip()
    remove_student_from_subject(subject_id, student_roll)
    return redirect(url_for('faculty_subject_detail', subject_id=subject_id))


if __name__ == '__main__':
    # Run the Flask development server
    app.run(debug=True)