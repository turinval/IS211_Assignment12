import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g

app = Flask(__name__)
app.secret_key = 'dev_secret_key_change_in_prod'
DATABASE = 'hw13.db'


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        db = get_db()
        with open('schema.sql', 'r') as f:
            db.executescript(f.read())
        db.commit()


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


@app.route('/')
def index():
    return redirect(url_for('dashboard') if session.get('logged_in') else url_for('login'))


# Part II - Teacher Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if username == 'admin' and password == 'password':
            session['logged_in'] = True
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.')
            return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# Part III - Dashboard
@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    students = db.execute('SELECT id, first_name, last_name FROM students').fetchall()
    quizzes = db.execute('SELECT id, subject, num_questions, quiz_date FROM quizzes').fetchall()
    return render_template('dashboard.html', students=students, quizzes=quizzes)


# Part IV - Add Student
@app.route('/student/add', methods=['GET', 'POST'])
@login_required
def add_student():
    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()

        if not first_name or not last_name:
            flash('Both first name and last name are required.')
            return render_template('add_student.html')

        try:
            db = get_db()
            db.execute(
                'INSERT INTO students (first_name, last_name) VALUES (?, ?)',
                (first_name, last_name)
            )
            db.commit()
            return redirect(url_for('dashboard'))
        except sqlite3.Error as e:
            flash(f'Database error: {e}')
            return render_template('add_student.html')

    return render_template('add_student.html')


# Part V - Add Quiz
@app.route('/quiz/add', methods=['GET', 'POST'])
@login_required
def add_quiz():
    if request.method == 'POST':
        subject = request.form.get('subject', '').strip()
        num_questions = request.form.get('num_questions', '').strip()
        quiz_date = request.form.get('quiz_date', '').strip()

        if not subject or not num_questions or not quiz_date:
            flash('All fields are required.')
            return render_template('add_quiz.html')

        try:
            num_q = int(num_questions)
            if num_q <= 0:
                raise ValueError('Number of questions must be positive.')
            db = get_db()
            db.execute(
                'INSERT INTO quizzes (subject, num_questions, quiz_date) VALUES (?, ?, ?)',
                (subject, num_q, quiz_date)
            )
            db.commit()
            return redirect(url_for('dashboard'))
        except (ValueError, sqlite3.Error) as e:
            flash(f'Error adding quiz: {e}')
            return render_template('add_quiz.html')

    return render_template('add_quiz.html')


# Part VI - View Quiz Results (with Optional JOIN for Subject & Date)
@app.route('/student/<int:student_id>')
@login_required
def student_results(student_id):
    db = get_db()
    student = db.execute(
        'SELECT id, first_name, last_name FROM students WHERE id = ?',
        (student_id,)
    ).fetchone()

    if student is None:
        flash('Student not found.')
        return redirect(url_for('dashboard'))

    results = db.execute('''
        SELECT r.quiz_id, q.subject, q.quiz_date, r.score
        FROM results r
        JOIN quizzes q ON r.quiz_id = q.id
        WHERE r.student_id = ?
    ''', (student_id,)).fetchall()

    return render_template('student_results.html', student=student, results=results)


# Part VII - Add Quiz Result
@app.route('/results/add', methods=['GET', 'POST'])
@login_required
def add_result():
    db = get_db()
    students = db.execute('SELECT id, first_name, last_name FROM students').fetchall()
    quizzes = db.execute('SELECT id, subject, quiz_date FROM quizzes').fetchall()

    if request.method == 'POST':
        student_id = request.form.get('student_id')
        quiz_id = request.form.get('quiz_id')
        score = request.form.get('score', '').strip()

        try:
            score_val = int(score)
            if not (0 <= score_val <= 100):
                raise ValueError('Score must be between 0 and 100.')

            db.execute(
                'INSERT INTO results (student_id, quiz_id, score) VALUES (?, ?, ?)',
                (int(student_id), int(quiz_id), score_val)
            )
            db.commit()
            return redirect(url_for('dashboard'))
        except (ValueError, TypeError, sqlite3.Error) as e:
            flash(f'Error adding result: {e}')
            return render_template('add_result.html', students=students, quizzes=quizzes)

    return render_template('add_result.html', students=students, quizzes=quizzes)


if __name__ == '__main__':
    app.run(debug=True)
