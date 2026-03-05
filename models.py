"""
models.py — Database Schemas for Smart AI Study Planner
Defines: User, Subject, Topic, Schedule, StudySession
"""

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta

db = SQLAlchemy()

# ─────────────────────────────────────────────
# USER MODEL
# ─────────────────────────────────────────────
class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id               = db.Column(db.Integer, primary_key=True)
    username         = db.Column(db.String(80),  unique=True, nullable=False)
    email            = db.Column(db.String(120), unique=True, nullable=False)
    password_hash    = db.Column(db.String(256), nullable=False)
    daily_hours      = db.Column(db.Float, default=4.0)          # Available study hours / day
    streak_count     = db.Column(db.Integer, default=0)
    last_study_date  = db.Column(db.Date, nullable=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    subjects         = db.relationship('Subject', backref='owner', lazy='dynamic', cascade='all, delete-orphan')
    study_sessions   = db.relationship('StudySession', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    schedules        = db.relationship('Schedule', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    # ── Auth helpers ──────────────────────────
    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    # ── Streak logic ──────────────────────────
    def update_streak(self):
        """
        Call whenever a topic is marked complete.
        - If last study was yesterday  → increment streak
        - If last study was today      → no change (already counted)
        - Otherwise                    → reset to 1
        """
        today = date.today()
        if self.last_study_date == today:
            return  # Already updated today
        elif self.last_study_date == today - timedelta(days=1):
            self.streak_count += 1
        else:
            self.streak_count = 1   # Reset on missed day
        self.last_study_date = today

    def __repr__(self):
        return f'<User {self.username}>'


# ─────────────────────────────────────────────
# SUBJECT MODEL
# ─────────────────────────────────────────────
class Subject(db.Model):
    __tablename__ = 'subjects'

    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name        = db.Column(db.String(120), nullable=False)
    exam_date   = db.Column(db.Date, nullable=True)          # Used for countdown & priority calc
    color       = db.Column(db.String(7), default='#6c63ff') # Hex color for UI differentiation
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    topics      = db.relationship('Topic', backref='subject', lazy='dynamic', cascade='all, delete-orphan')

    # ── Computed properties ───────────────────
    @property
    def days_until_exam(self) -> int | None:
        if self.exam_date:
            delta = (self.exam_date - date.today()).days
            return max(delta, 1)   # Never return 0 to avoid division-by-zero
        return None

    @property
    def total_topics(self) -> int:
        return self.topics.count()

    @property
    def completed_topics(self) -> int:
        return self.topics.filter_by(status='completed').count()

    @property
    def completion_percentage(self) -> float:
        total = self.total_topics
        return round((self.completed_topics / total) * 100, 1) if total > 0 else 0.0

    @property
    def needs_revision_flag(self) -> bool:
        """True if exam is within 3 days — triggers Smart Revision mode."""
        if self.days_until_exam is not None:
            return self.days_until_exam <= 3
        return False

    def __repr__(self):
        return f'<Subject {self.name}>'


# ─────────────────────────────────────────────
# TOPIC MODEL
# ─────────────────────────────────────────────
DIFFICULTY_MAP  = {'easy': 1, 'medium': 2, 'hard': 3}
PRIORITY_MAP    = {'low': 1,  'normal': 2, 'important': 3}
STATUS_CHOICES  = ['pending', 'in_progress', 'completed']

class Topic(db.Model):
    __tablename__ = 'topics'

    id             = db.Column(db.Integer, primary_key=True)
    subject_id     = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    name           = db.Column(db.String(200), nullable=False)
    description    = db.Column(db.Text, nullable=True)

    # Scheduler inputs
    difficulty     = db.Column(db.String(10), default='medium')   # easy / medium / hard
    priority       = db.Column(db.String(10), default='normal')   # low / normal / important
    estimated_hrs  = db.Column(db.Float, default=1.0)             # User's time estimate

    # Status tracking
    status         = db.Column(db.String(15), default='pending')  # pending / in_progress / completed
    completed_at   = db.Column(db.DateTime, nullable=True)

    # Revision flag (set automatically by scheduler)
    flagged_revision = db.Column(db.Boolean, default=False)

    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    schedule_slots = db.relationship('Schedule', backref='topic', lazy='dynamic', cascade='all, delete-orphan')

    # ── Computed helpers ──────────────────────
    @property
    def difficulty_score(self) -> int:
        return DIFFICULTY_MAP.get(self.difficulty, 2)

    @property
    def priority_score(self) -> int:
        return PRIORITY_MAP.get(self.priority, 2)

    def compute_priority_score(self, days_until_exam: int) -> float:
        """
        Weighted Priority Formula:
            Priority = ((difficulty * diff_weight) + (weakness * weak_weight)) / days_until_exam

        Here:
          - difficulty_score  (1–3) maps from easy/medium/hard
          - priority_score    (1–3) acts as a proxy for "user-defined weakness/importance"
          - diff_weight = 0.6, weak_weight = 0.4  (difficulty matters slightly more)
          - days_until_exam   prevents division-by-zero (min=1)

        Higher score → schedule sooner (front-load hard/important topics).
        """
        diff_weight = 0.6
        weak_weight = 0.4
        days = max(days_until_exam, 1)

        score = (
            (self.difficulty_score * diff_weight) +
            (self.priority_score   * weak_weight)
        ) / days

        return round(score, 6)

    def mark_complete(self, user: 'User'):
        """Mark topic done and update user streak."""
        self.status       = 'completed'
        self.completed_at = datetime.utcnow()
        user.update_streak()

    def __repr__(self):
        return f'<Topic {self.name} [{self.difficulty}/{self.status}]>'


# ─────────────────────────────────────────────
# SCHEDULE MODEL  (Generated Timetable Slots)
# ─────────────────────────────────────────────
class Schedule(db.Model):
    __tablename__ = 'schedule'

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    topic_id       = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=False)
    scheduled_date = db.Column(db.Date, nullable=False)
    allocated_hrs  = db.Column(db.Float, nullable=False)         # Hours allocated to this slot
    priority_score = db.Column(db.Float, nullable=True)          # Stored for reference/sorting
    is_revision    = db.Column(db.Boolean, default=False)        # True = Smart Revision slot
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return (f'<Schedule {self.scheduled_date} | '
                f'Topic#{self.topic_id} | {self.allocated_hrs}h>')


# ─────────────────────────────────────────────
# STUDY SESSION MODEL  (Actual time logged)
# ─────────────────────────────────────────────
class StudySession(db.Model):
    __tablename__ = 'study_sessions'

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    topic_id     = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=True)
    date         = db.Column(db.Date, default=date.today)
    hours_spent  = db.Column(db.Float, nullable=False, default=0.0)
    notes        = db.Column(db.Text, nullable=True)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship back to topic (no back-populate to keep it clean)
    topic        = db.relationship('Topic', foreign_keys=[topic_id])

    def __repr__(self):
        return f'<StudySession {self.date} | {self.hours_spent}h>'
