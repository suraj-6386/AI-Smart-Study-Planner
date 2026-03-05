"""
app.py — Main Flask Application
Smart AI Study Planner
"""

from flask import (Flask, render_template, redirect, url_for,
                   request, flash, jsonify, abort)
from flask_login import (LoginManager, login_user, logout_user,
                         login_required, current_user)
from datetime import date, datetime, timedelta
from config import Config
from models import db, User, Subject, Topic, Schedule, StudySession
from scheduler_logic import (StudyScheduler, flag_revision_topics,
                              compute_weekly_analytics)

# ─────────────────────────────────────────────
# App Setup
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view    = 'login'
login_manager.login_message = 'Please log in to access your study planner.'
login_manager.login_message_category = 'info'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ─────────────────────────────────────────────
# Auth Routes
# ─────────────────────────────────────────────
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username     = request.form.get('username', '').strip()
        email        = request.form.get('email', '').strip().lower()
        password     = request.form.get('password', '')
        confirm_pwd  = request.form.get('confirm_password', '')
        daily_hours  = float(request.form.get('daily_hours', 4.0))

        errors = []
        if not username or len(username) < 3:
            errors.append('Username must be at least 3 characters.')
        if not email or '@' not in email:
            errors.append('Please enter a valid email address.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm_pwd:
            errors.append('Passwords do not match.')
        if User.query.filter_by(username=username).first():
            errors.append('Username already taken.')
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('login.html', mode='register',
                                   form_data={'username': username, 'email': email,
                                              'daily_hours': daily_hours})

        user = User(username=username, email=email, daily_hours=daily_hours)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Account created! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('login.html', mode='register')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        password   = request.form.get('password', '')
        remember   = request.form.get('remember', False)

        user = (User.query.filter_by(username=identifier).first() or
                User.query.filter_by(email=identifier).first())

        if user and user.check_password(password):
            login_user(user, remember=bool(remember))
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))

        flash('Invalid username/email or password.', 'danger')

    return render_template('login.html', mode='login')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ─────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    subjects = Subject.query.filter_by(user_id=current_user.id).all()

    # Exam countdowns
    countdowns = []
    for subj in subjects:
        if subj.exam_date:
            days = subj.days_until_exam
            countdowns.append({
                'name'     : subj.name,
                'days'     : days,
                'color'    : subj.color,
                'exam_date': subj.exam_date.strftime('%b %d, %Y'),
                'urgent'   : days <= 3,
            })
    countdowns.sort(key=lambda x: x['days'])

    # Progress for each subject
    subject_progress = [
        {
            'name'      : s.name,
            'color'     : s.color,
            'pct'       : s.completion_percentage,
            'done'      : s.completed_topics,
            'total'     : s.total_topics,
        }
        for s in subjects
    ]

    # Weekly analytics
    today    = date.today()
    week_ago = today - timedelta(days=6)
    sessions = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.date >= week_ago
    ).all()
    week_schedules = Schedule.query.filter(
        Schedule.user_id == current_user.id,
        Schedule.scheduled_date >= week_ago,
        Schedule.scheduled_date <= today
    ).all()
    weekly = compute_weekly_analytics(sessions, week_schedules)

    # Revision flags
    revision_topics = flag_revision_topics(subjects)

    # Today's schedule
    today_slots = Schedule.query.filter_by(
        user_id=current_user.id,
        scheduled_date=today
    ).join(Topic).join(Subject).all()

    return render_template('dashboard.html',
        subjects         = subjects,
        subject_progress = subject_progress,
        countdowns       = countdowns,
        weekly           = weekly,
        revision_topics  = revision_topics,
        today_slots      = today_slots,
        user             = current_user,
        today            = today,
    )


# ─────────────────────────────────────────────
# Syllabus — Subjects
# ─────────────────────────────────────────────
@app.route('/syllabus')
@login_required
def syllabus():
    subjects = Subject.query.filter_by(user_id=current_user.id).order_by(Subject.exam_date).all()
    return render_template('syllabus.html', subjects=subjects)


@app.route('/subject/add', methods=['POST'])
@login_required
def add_subject():
    name      = request.form.get('name', '').strip()
    exam_date = request.form.get('exam_date', '')
    color     = request.form.get('color', '#6c63ff')

    if not name:
        flash('Subject name is required.', 'danger')
        return redirect(url_for('syllabus'))

    subj = Subject(
        user_id  = current_user.id,
        name     = name,
        color    = color,
        exam_date= datetime.strptime(exam_date, '%Y-%m-%d').date() if exam_date else None,
    )
    db.session.add(subj)
    db.session.commit()
    flash(f'Subject "{name}" added!', 'success')
    return redirect(url_for('syllabus'))


@app.route('/subject/<int:subject_id>/edit', methods=['POST'])
@login_required
def edit_subject(subject_id):
    subj = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()
    subj.name  = request.form.get('name', subj.name).strip()
    subj.color = request.form.get('color', subj.color)
    exam_date  = request.form.get('exam_date', '')
    subj.exam_date = datetime.strptime(exam_date, '%Y-%m-%d').date() if exam_date else None
    db.session.commit()
    flash(f'Subject "{subj.name}" updated.', 'success')
    return redirect(url_for('syllabus'))


@app.route('/subject/<int:subject_id>/delete', methods=['POST'])
@login_required
def delete_subject(subject_id):
    subj = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()
    db.session.delete(subj)
    db.session.commit()
    flash(f'Subject "{subj.name}" deleted.', 'info')
    return redirect(url_for('syllabus'))


# ─────────────────────────────────────────────
# Syllabus — Topics
# ─────────────────────────────────────────────
@app.route('/subject/<int:subject_id>/topic/add', methods=['POST'])
@login_required
def add_topic(subject_id):
    subj = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()

    topic = Topic(
        subject_id    = subj.id,
        name          = request.form.get('name', '').strip(),
        description   = request.form.get('description', '').strip(),
        difficulty    = request.form.get('difficulty', 'medium'),
        priority      = request.form.get('priority', 'normal'),
        estimated_hrs = float(request.form.get('estimated_hrs', 1.0)),
    )
    if not topic.name:
        flash('Topic name is required.', 'danger')
        return redirect(url_for('syllabus'))

    db.session.add(topic)
    db.session.commit()
    flash(f'Topic "{topic.name}" added to {subj.name}.', 'success')
    return redirect(url_for('syllabus'))


@app.route('/topic/<int:topic_id>/status', methods=['POST'])
@login_required
def update_topic_status(topic_id):
    """Mark topic as completed / pending — updates streak."""
    topic = (Topic.query.join(Subject)
             .filter(Topic.id == topic_id, Subject.user_id == current_user.id)
             .first_or_404())

    new_status = request.form.get('status', 'pending')
    if new_status == 'completed' and topic.status != 'completed':
        topic.mark_complete(current_user)
    else:
        topic.status       = new_status
        topic.completed_at = None

    db.session.commit()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'status': 'ok', 'new_status': topic.status,
                        'streak': current_user.streak_count})
    return redirect(url_for('syllabus'))


@app.route('/topic/<int:topic_id>/delete', methods=['POST'])
@login_required
def delete_topic(topic_id):
    topic = (Topic.query.join(Subject)
             .filter(Topic.id == topic_id, Subject.user_id == current_user.id)
             .first_or_404())
    subject_id = topic.subject_id
    db.session.delete(topic)
    db.session.commit()
    flash('Topic deleted.', 'info')
    return redirect(url_for('syllabus'))


# ─────────────────────────────────────────────
# Scheduler — Generate Timetable
# ─────────────────────────────────────────────
@app.route('/timetable')
@login_required
def timetable():
    subjects = Subject.query.filter_by(user_id=current_user.id).all()
    # Load previously saved schedule for next 30 days
    end_date = date.today() + timedelta(days=29)
    schedule_rows = (Schedule.query
                     .filter(Schedule.user_id == current_user.id,
                             Schedule.scheduled_date >= date.today(),
                             Schedule.scheduled_date <= end_date)
                     .join(Topic).join(Subject)
                     .order_by(Schedule.scheduled_date, Schedule.priority_score.desc())
                     .all())

    # Group by date
    schedule_by_date = {}
    for row in schedule_rows:
        key = row.scheduled_date
        if key not in schedule_by_date:
            schedule_by_date[key] = []
        schedule_by_date[key].append(row)

    return render_template('timetable.html',
        subjects         = subjects,
        schedule_by_date = schedule_by_date,
        today            = date.today(),
    )


@app.route('/timetable/generate', methods=['POST'])
@login_required
def generate_timetable():
    """Run the scheduler and persist results to the DB."""
    subjects = Subject.query.filter_by(user_id=current_user.id).all()

    if not subjects:
        flash('Please add subjects and topics before generating a schedule.', 'warning')
        return redirect(url_for('timetable'))

    # Clear existing future schedule for this user
    Schedule.query.filter(
        Schedule.user_id == current_user.id,
        Schedule.scheduled_date >= date.today()
    ).delete()

    scheduler = StudyScheduler(
        user         = current_user,
        subjects     = subjects,
        horizon_days = int(request.form.get('horizon_days', 30)),
    )
    result = scheduler.generate()

    # Persist new schedule
    rows_added = 0
    for day_plan in result.daily_plans:
        for slot in day_plan.slots:
            row = Schedule(
                user_id        = current_user.id,
                topic_id       = slot.topic_id,
                scheduled_date = slot.scheduled_date,
                allocated_hrs  = slot.allocated_hrs,
                priority_score = slot.priority_score,
                is_revision    = slot.is_revision,
            )
            db.session.add(row)
            rows_added += 1

    db.session.commit()

    if result.unscheduled:
        flash(f'Schedule generated! {rows_added} slots created. '
              f'{len(result.unscheduled)} topics could not fit — increase daily hours.', 'warning')
    else:
        flash(f'Schedule generated! {rows_added} slots across {len(result.daily_plans)} days.', 'success')

    return redirect(url_for('timetable'))


# ─────────────────────────────────────────────
# Study Session Logging
# ─────────────────────────────────────────────
@app.route('/session/log', methods=['POST'])
@login_required
def log_session():
    hours    = float(request.form.get('hours', 0))
    topic_id = request.form.get('topic_id')
    notes    = request.form.get('notes', '').strip()

    if hours <= 0:
        flash('Please enter a valid number of hours.', 'warning')
        return redirect(url_for('dashboard'))

    session = StudySession(
        user_id     = current_user.id,
        topic_id    = int(topic_id) if topic_id else None,
        hours_spent = hours,
        notes       = notes,
        date        = date.today(),
    )
    db.session.add(session)
    db.session.commit()
    flash(f'{hours}h study session logged!', 'success')
    return redirect(url_for('dashboard'))


# ─────────────────────────────────────────────
# Settings
# ─────────────────────────────────────────────
@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        current_user.daily_hours = float(request.form.get('daily_hours', 4.0))
        db.session.commit()
        flash('Settings saved.', 'success')
        return redirect(url_for('dashboard'))
    return render_template('settings.html')


# ─────────────────────────────────────────────
# API Endpoints (AJAX)
# ─────────────────────────────────────────────
@app.route('/api/subject/<int:subject_id>/progress')
@login_required
def api_subject_progress(subject_id):
    subj = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()
    return jsonify({
        'done'       : subj.completed_topics,
        'total'      : subj.total_topics,
        'percentage' : subj.completion_percentage,
    })


@app.route('/api/dashboard/data')
@login_required
def api_dashboard_data():
    """JSON endpoint for Chart.js charts."""
    subjects = Subject.query.filter_by(user_id=current_user.id).all()
    today    = date.today()
    week_ago = today - timedelta(days=6)

    sessions = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.date    >= week_ago
    ).all()
    week_schedules = Schedule.query.filter(
        Schedule.user_id        == current_user.id,
        Schedule.scheduled_date >= week_ago,
        Schedule.scheduled_date <= today
    ).all()

    weekly = compute_weekly_analytics(sessions, week_schedules)

    # Donut chart data
    total_topics     = sum(s.total_topics     for s in subjects)
    completed_topics = sum(s.completed_topics for s in subjects)
    pending_topics   = total_topics - completed_topics

    return jsonify({
        'weekly'          : weekly,
        'donut'           : {
            'labels' : ['Completed', 'Remaining'],
            'data'   : [completed_topics, pending_topics],
            'colors' : ['#6c63ff', '#2d2d4e'],
        },
        'streak'          : current_user.streak_count,
    })


# ─────────────────────────────────────────────
# DB Init & Entry Point
# ─────────────────────────────────────────────
def create_tables():
    with app.app_context():
        db.create_all()
        print('✅ Database tables created.')


if __name__ == '__main__':
    create_tables()
    app.run(debug=True, port=5000)
