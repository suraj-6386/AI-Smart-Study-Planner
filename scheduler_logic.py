"""
scheduler_logic.py — Weighted Priority Scheduling Algorithm
============================================================
Core Formula:
    Priority = ((Difficulty × diff_weight) + (Weakness × weak_weight)) / Days_Until_Exam

Rules:
  - Hard + Important topics with near exam dates get the highest priority score.
  - Topics are front-loaded: highest priority scheduled earliest.
  - Each day respects the user's available_hours budget.
  - Topics flagged for revision (exam ≤ 3 days) are injected as revision slots.
  - Completed topics are skipped.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models import User, Subject, Topic

# ─────────────────────────────────────────────
# DATA CLASSES  (pure-Python, no DB dependency)
# ─────────────────────────────────────────────
@dataclass
class TopicSlot:
    """Represents a unit of scheduled study time for a single topic."""
    topic_id       : int
    topic_name     : str
    subject_name   : str
    subject_color  : str
    scheduled_date : date
    allocated_hrs  : float
    priority_score : float
    is_revision    : bool = False
    difficulty     : str  = 'medium'
    priority       : str  = 'normal'


@dataclass
class DayPlan:
    """A single day's study plan."""
    day            : date
    slots          : list[TopicSlot] = field(default_factory=list)
    total_hrs      : float = 0.0

    def add_slot(self, slot: TopicSlot):
        self.slots.append(slot)
        self.total_hrs += slot.allocated_hrs


@dataclass
class ScheduleResult:
    """Full generated schedule returned to the caller."""
    user_id        : int
    generated_on   : date
    daily_plans    : list[DayPlan] = field(default_factory=list)
    unscheduled    : list[dict]    = field(default_factory=list)  # Topics that couldn't fit
    total_topics   : int = 0
    scheduled_count: int = 0

    @property
    def coverage_pct(self) -> float:
        if self.total_topics == 0:
            return 100.0
        return round(self.scheduled_count / self.total_topics * 100, 1)


# ─────────────────────────────────────────────
# PRIORITY SCORER
# ─────────────────────────────────────────────
DIFFICULTY_MAP = {'easy': 1, 'medium': 2, 'hard': 3}
PRIORITY_MAP   = {'low': 1,  'normal': 2, 'important': 3}

DIFF_WEIGHT = 0.6   # Difficulty carries 60% weight
WEAK_WEIGHT = 0.4   # User-defined priority/weakness carries 40% weight


def compute_topic_priority(difficulty: str, priority: str, days_until_exam: int) -> float:
    """
    Standalone priority scorer — can be used without DB objects.

    Args:
        difficulty      : 'easy' | 'medium' | 'hard'
        priority        : 'low'  | 'normal' | 'important'
        days_until_exam : positive int (1 = exam tomorrow)

    Returns:
        float priority score — higher means schedule sooner.
    """
    d_score  = DIFFICULTY_MAP.get(difficulty, 2)
    p_score  = PRIORITY_MAP.get(priority, 2)
    days     = max(days_until_exam, 1)      # Guard against 0 or negative

    return round(((d_score * DIFF_WEIGHT) + (p_score * WEAK_WEIGHT)) / days, 6)


# ─────────────────────────────────────────────
# MAIN SCHEDULER CLASS
# ─────────────────────────────────────────────
class StudyScheduler:
    """
    Generates a day-by-day study timetable for a user.

    Usage:
        scheduler = StudyScheduler(user, subjects, start_date=date.today())
        result    = scheduler.generate()
    """

    def __init__(
        self,
        user        : 'User',
        subjects    : list['Subject'],
        start_date  : date | None = None,
        horizon_days: int = 30,       # How far ahead to plan
    ):
        self.user         = user
        self.subjects     = subjects
        self.start_date   = start_date or date.today()
        self.horizon_days = horizon_days
        self.avail_hours  = max(user.daily_hours, 0.5)  # Minimum 30 min/day

    # ── Public entry point ────────────────────
    def generate(self) -> ScheduleResult:
        """
        Main scheduling pipeline:
          1. Collect all pending/in-progress topics across all subjects.
          2. Score each topic with the weighted priority formula.
          3. Flag revision topics (exam ≤ 3 days).
          4. Sort by priority score (descending → highest first).
          5. Greedily assign topics to days respecting daily hour budget.
        """
        result = ScheduleResult(
            user_id      = self.user.id,
            generated_on = self.start_date,
        )

        # Step 1 — Gather scoreable topics
        scoreable = self._gather_topics()
        result.total_topics = len(scoreable)

        if not scoreable:
            return result   # Nothing to schedule

        # Step 2 — Score & sort
        scored = self._score_and_sort(scoreable)

        # Step 3 — Allocate days
        result.daily_plans, result.unscheduled = self._allocate_days(scored)
        result.scheduled_count = sum(len(dp.slots) for dp in result.daily_plans)

        return result

    # ── Internal helpers ──────────────────────
    def _gather_topics(self) -> list[dict]:
        """Collect pending/in-progress topics from all subjects."""
        pool = []
        for subject in self.subjects:
            days = subject.days_until_exam   # None if no exam date set
            for topic in subject.topics.all():
                if topic.status == 'completed':
                    continue    # Skip done topics

                pool.append({
                    'topic'           : topic,
                    'subject'         : subject,
                    'days_until_exam' : days if days is not None else self.horizon_days,
                    'is_revision'     : subject.needs_revision_flag,
                })
        return pool

    def _score_and_sort(self, pool: list[dict]) -> list[dict]:
        """Attach priority score to each pool item and sort high→low."""
        for item in pool:
            topic   = item['topic']
            item['score'] = compute_topic_priority(
                difficulty      = topic.difficulty,
                priority        = topic.priority,
                days_until_exam = item['days_until_exam'],
            )

        # Primary sort: score descending (higher = sooner)
        # Secondary sort: exam proximity ascending (earlier exam first if tied)
        pool.sort(key=lambda x: (-x['score'], x['days_until_exam']))
        return pool

    def _allocate_days(
        self, scored: list[dict]
    ) -> tuple[list[DayPlan], list[dict]]:
        """
        Greedy allocation:
        - Iterate over plan horizon day by day.
        - For each day, fill up to available_hours with the highest-priority topics.
        - Revision topics are injected into days where exam ≤ 3 away.
        - Remaining unscheduled topics are returned as 'overflow'.
        """
        # Build a queue — revision topics come absolutely first
        revision_topics = [t for t in scored if t['is_revision']]
        normal_topics   = [t for t in scored if not t['is_revision']]
        queue           = revision_topics + normal_topics   # Revision front-loaded

        daily_plans : list[DayPlan] = []
        unscheduled : list[dict]    = []
        queue_idx   : int           = 0

        for day_offset in range(self.horizon_days):
            if queue_idx >= len(queue):
                break   # All topics scheduled

            current_day = self.start_date + timedelta(days=day_offset)
            day_plan    = DayPlan(day=current_day)
            hours_left  = self.avail_hours

            while queue_idx < len(queue) and hours_left > 0:
                item  = queue[queue_idx]
                topic = item['topic']

                # How many hours to allocate to this topic today?
                alloc = self._compute_allocation(topic, hours_left)

                if alloc <= 0:
                    queue_idx += 1   # Skip — zero-estimate topic
                    continue

                slot = TopicSlot(
                    topic_id       = topic.id,
                    topic_name     = topic.name,
                    subject_name   = item['subject'].name,
                    subject_color  = item['subject'].color,
                    scheduled_date = current_day,
                    allocated_hrs  = alloc,
                    priority_score = item['score'],
                    is_revision    = item['is_revision'],
                    difficulty     = topic.difficulty,
                    priority       = topic.priority,
                )
                day_plan.add_slot(slot)
                hours_left -= alloc

                # If topic fully scheduled, move to next
                queue_idx += 1

            if day_plan.slots:
                daily_plans.append(day_plan)

        # Anything left in queue is unscheduled (overflow)
        for item in queue[queue_idx:]:
            unscheduled.append({
                'topic_id'  : item['topic'].id,
                'topic_name': item['topic'].name,
                'subject'   : item['subject'].name,
            })

        return daily_plans, unscheduled

    def _compute_allocation(self, topic: 'Topic', hours_left: float) -> float:
        """
        Decide how many hours to assign on this day for a topic.

        Strategy:
          - Use topic's estimated_hrs as the target.
          - Never exceed hours_left in a single day.
          - Minimum meaningful session = 0.5 h (30 min).
          - Round to nearest 0.5 h for clean schedule display.
        """
        target  = topic.estimated_hrs if topic.estimated_hrs > 0 else 1.0
        alloc   = min(target, hours_left)
        # Snap to 0.5-hour blocks
        alloc   = round(alloc * 2) / 2
        return alloc if alloc >= 0.5 else 0.0


# ─────────────────────────────────────────────
# WEEKLY ANALYTICS HELPER
# ─────────────────────────────────────────────
def compute_weekly_analytics(study_sessions: list, schedule_slots: list) -> dict:
    """
    Generate weekly summary for the dashboard analytics widget.

    Args:
        study_sessions : list of StudySession ORM objects for the past 7 days
        schedule_slots : list of Schedule ORM objects for the past 7 days

    Returns:
        dict with per-day breakdown and totals.
    """
    today    = date.today()
    week_ago = today - timedelta(days=6)

    # Build day-indexed buckets
    days = {week_ago + timedelta(days=i): {'planned': 0.0, 'actual': 0.0, 'topics_done': 0}
            for i in range(7)}

    for sess in study_sessions:
        day = sess.date
        if day in days:
            days[day]['actual'] += sess.hours_spent

    for slot in schedule_slots:
        day = slot.scheduled_date
        if day in days:
            days[day]['planned'] += slot.allocated_hrs

    labels        = [d.strftime('%a %d') for d in sorted(days)]
    planned_hrs   = [days[d]['planned'] for d in sorted(days)]
    actual_hrs    = [days[d]['actual']  for d in sorted(days)]
    total_planned = round(sum(planned_hrs), 1)
    total_actual  = round(sum(actual_hrs), 1)

    return {
        'labels'           : labels,
        'planned_hrs'      : planned_hrs,
        'actual_hrs'       : actual_hrs,
        'total_planned'    : total_planned,
        'total_actual'     : total_actual,
        'total_planned_hrs': total_planned,
        'total_actual_hrs' : total_actual,
        'efficiency'       : round((total_actual / total_planned * 100) if total_planned else 0, 1),
        'efficiency_pct'   : round((total_actual / total_planned * 100) if total_planned else 0, 1),
    }


# ─────────────────────────────────────────────
# REVISION FLAGGING UTILITY
# ─────────────────────────────────────────────
def flag_revision_topics(subjects: list['Subject']) -> list[dict]:
    """
    Scan all subjects and return topics that should be flagged for
    Smart Revision (exam within 3 days and topic is not yet completed).
    """
    flagged = []
    for subject in subjects:
        if subject.needs_revision_flag:
            for topic in subject.topics.filter_by(status='pending').all():
                flagged.append({
                    'topic_id'    : topic.id,
                    'topic_name'  : topic.name,
                    'subject_name': subject.name,
                    'exam_date'   : subject.exam_date.isoformat(),
                    'days_left'   : subject.days_until_exam,
                })
    return flagged
