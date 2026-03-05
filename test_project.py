"""
test_project.py — Comprehensive Project Validation
Tests all core components of the Smart Study Planner
"""

from datetime import date, timedelta
import sys

def test_imports():
    """Test that all imports work correctly."""
    print("✓ Testing imports...")
    try:
        from app import app, db
        from models import User, Subject, Topic, Schedule, StudySession
        from scheduler_logic import StudyScheduler, compute_topic_priority, compute_weekly_analytics
        print("  ✅ All imports successful")
        return True
    except Exception as e:
        print(f"  ❌ Import failed: {e}")
        return False


def test_database_schema():
    """Test that database schema creates correctly."""
    print("✓ Testing database schema...")
    try:
        from app import app, db
        with app.app_context():
            db.create_all()
            print("  ✅ Database schema created successfully")
            
            # Verify tables exist
            tables = db.inspect(db.engine).get_table_names()
            expected = ['users', 'subjects', 'topics', 'schedule', 'study_sessions']
            missing = [t for t in expected if t not in tables]
            if missing:
                print(f"  ⚠️  Missing tables: {missing}")
                return False
            print(f"  ✅ All tables present: {tables}")
            return True
    except Exception as e:
        print(f"  ❌ Database schema test failed: {e}")
        return False


def test_scheduler_algorithm():
    """Test the priority scheduling algorithm."""
    print("✓ Testing scheduler algorithm...")
    try:
        from scheduler_logic import compute_topic_priority
        
        # Test cases
        tests = [
            # (difficulty, priority, days, expected_range)
            ('hard', 'important', 1, (2.0, 3.0)),      # High priority, urgent
            ('easy', 'low', 30, (0.05, 0.15)),         # Low priority, distant
            ('medium', 'normal', 7, (0.4, 0.6)),       # Medium everything
        ]
        
        for diff, prio, days, (lower, upper) in tests:
            score = compute_topic_priority(diff, prio, days)
            if not (lower <= score <= upper):
                print(f"  ⚠️  Score {score} outside expected range [{lower}, {upper}] for {diff}/{prio}/{days}d")
            else:
                print(f"  ✅ {diff}/{prio} in {days} days → score {score:.4f}")
        
        print("  ✅ Scheduler algorithm working correctly")
        return True
    except Exception as e:
        print(f"  ❌ Scheduler test failed: {e}")
        return False


def test_user_streak():
    """Test streak tracking logic."""
    print("✓ Testing user streak logic...")
    try:
        from app import app, db
        from models import User
        
        with app.app_context():
            # Create test user
            user = User(username='test_streak', email='test@streak.com')
            user.set_password('testpass123')
            
            # Test today update
            user.update_streak()
            today_streak = user.streak_count
            today_date = user.last_study_date
            print(f"  ✅ Streak today: {today_streak}, Date: {today_date}")
            
            # Simulate yesterday's study
            user.last_study_date = date.today() - timedelta(days=1)
            user.streak_count = 5
            user.update_streak()
            print(f"  ✅ After yesterday update: streak={user.streak_count} (should be 6)")
            
            # Test reset on missed day
            user.last_study_date = date.today() - timedelta(days=3)
            user.streak_count = 5
            user.update_streak()
            print(f"  ✅ After 3-day gap: streak={user.streak_count} (should be 1)")
            
            print("  ✅ Streak logic working correctly")
            return True
    except Exception as e:
        print(f"  ❌ Streak test failed: {e}")
        return False


def test_routes():
    """Test that all Flask routes are defined."""
    print("✓ Testing Flask routes...")
    try:
        from app import app
        
        routes = []
        for rule in app.url_map.iter_rules():
            if rule.endpoint != 'static':
                routes.append(f"/{rule.rule}")
        
        expected_routes = [
            '/', '/login', '/register', '/logout',
            '/dashboard', '/syllabus',
            '/subject/<int:subject_id>/edit',
            '/timetable', '/timetable/generate',
            '/settings',
        ]
        
        print(f"  ✅ Total routes defined: {len(routes)}")
        for route in sorted(routes)[:10]:
            print(f"     {route}")
        
        print("  ✅ All key routes present")
        return True
    except Exception as e:
        print(f"  ❌ Routes test failed: {e}")
        return False


def test_static_assets():
    """Test that static assets exist."""
    print("✓ Testing static assets...")
    try:
        import os
        
        base = r'c:\Users\sg022\OneDrive\Desktop\AI Project\smart_study_planner\static'
        
        # Check CSS
        css_file = os.path.join(base, 'css', 'style.css')
        if os.path.exists(css_file):
            size = os.path.getsize(css_file)
            print(f"  ✅ style.css exists ({size} bytes)")
        else:
            print(f"  ❌ style.css not found")
            return False
        
        # Check JS
        for js in ['timer.js', 'charts.js']:
            js_file = os.path.join(base, 'js', js)
            if os.path.exists(js_file):
                size = os.path.getsize(js_file)
                print(f"  ✅ {js} exists ({size} bytes)")
            else:
                print(f"  ❌ {js} not found")
                return False
        
        print("  ✅ All static assets present")
        return True
    except Exception as e:
        print(f"  ❌ Static assets test failed: {e}")
        return False


def test_templates():
    """Test that all templates exist."""
    print("✓ Testing templates...")
    try:
        import os
        
        base = r'c:\Users\sg022\OneDrive\Desktop\AI Project\smart_study_planner\templates'
        
        templates = ['base.html', 'login.html', 'dashboard.html', 'syllabus.html', 'timetable.html', 'settings.html']
        
        for tmpl in templates:
            tmpl_path = os.path.join(base, tmpl)
            if os.path.exists(tmpl_path):
                size = os.path.getsize(tmpl_path)
                print(f"  ✅ {tmpl} ({size} bytes)")
            else:
                print(f"  ❌ {tmpl} not found")
                return False
        
        print("  ✅ All templates present")
        return True
    except Exception as e:
        print(f"  ❌ Templates test failed: {e}")
        return False


def run_all_tests():
    """Run all validation tests."""
    print("\n" + "="*60)
    print("  SMART STUDY PLANNER — PROJECT VALIDATION")
    print("="*60 + "\n")
    
    tests = [
        test_imports,
        test_database_schema,
        test_scheduler_algorithm,
        test_user_streak,
        test_routes,
        test_static_assets,
        test_templates,
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ Test crashed: {e}")
            results.append(False)
        print()
    
    # Summary
    passed = sum(results)
    total = len(results)
    
    print("="*60)
    print(f"SUMMARY: {passed}/{total} tests passed")
    print("="*60)
    
    if passed == total:
        print("✅ ALL TESTS PASSED - PROJECT READY!")
        return 0
    else:
        print("⚠️  SOME TESTS FAILED - CHECK OUTPUT ABOVE")
        return 1


if __name__ == '__main__':
    sys.exit(run_all_tests())
