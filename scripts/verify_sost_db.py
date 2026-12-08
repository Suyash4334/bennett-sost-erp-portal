"""
Verify the Bennett University SOST College ERP SQLite database integrity and counts.

Usage:
    python scripts/verify_sost_db.py
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")

sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from sqlalchemy import case, func
from app.database import SessionLocal
from app.models import (
    Appointment,
    Assessment,
    Assignment,
    AttendanceRecord,
    Course,
    CourseEnrollment,
    GradeRecord,
    Notice,
    ScheduleItem,
    Slot,
    Submission,
    User,
)


def main() -> None:
    db = SessionLocal()
    try:
        print("=== BENNETT UNIVERSITY SOST ERP — DATABASE VERIFICATION REPORT ===")
        print(
            f"{'Year':<8} {'Batches':>7} {'Students':>8} {'Subjects':>8} "
            f"{'Attendance':>11} {'Submissions':>12} {'Gradebook':>10} {'Appointments':>13}  Subject Codes"
        )
        print("-" * 116)

        total_students = 0
        all_names = set()
        for yr in (1, 2, 3, 4):
            stus = db.query(User).filter(User.role == "student", User.academic_year == yr).all()
            stu_ids = [s.id for s in stus]
            all_names.update(s.name for s in stus)
            batches = sorted({s.batch for s in stus if s.batch})
            courses = db.query(Course).filter(Course.academic_year == yr).order_by(Course.code.asc()).all()
            course_codes = [c.code for c in courses]

            att_cnt = db.query(AttendanceRecord).filter(AttendanceRecord.student_id.in_(stu_ids)).count() if stu_ids else 0
            sub_cnt = db.query(Submission).filter(Submission.student_id.in_(stu_ids)).count() if stu_ids else 0
            grd_cnt = db.query(GradeRecord).filter(GradeRecord.student_id.in_(stu_ids)).count() if stu_ids else 0
            app_cnt = db.query(Appointment).filter(Appointment.student_id.in_(stu_ids)).count() if stu_ids else 0

            att_rows = (
                db.query(
                    AttendanceRecord.student_id,
                    func.count(AttendanceRecord.id).label("tot"),
                    func.sum(case((AttendanceRecord.status.in_(["PRESENT", "LATE"]), 1), else_=0)).label("att"),
                )
                .filter(AttendanceRecord.student_id.in_(stu_ids))
                .group_by(AttendanceRecord.student_id)
                .all()
                if stu_ids
                else []
            )
            healthy = borderline = shortage = 0
            for r in att_rows:
                pct = (r.att / r.tot * 100.0) if r.tot else 0.0
                if pct >= 78.0:
                    healthy += 1
                elif pct >= 75.0:
                    borderline += 1
                else:
                    shortage += 1

            total_students += len(stus)
            print(
                f"Year {yr:<3} {len(batches):>7} {len(stus):>8} {len(courses):>8} "
                f"{att_cnt:>11} {sub_cnt:>12} {grd_cnt:>10} {app_cnt:>13}  "
                f"{', '.join(course_codes)} (H:{healthy}/B:{borderline}/S:{shortage})"
            )

        print("-" * 116)
        print(
            f"TOTALS:  1 Admin | {db.query(User).filter(User.role == 'faculty').count()} Faculty | "
            f"{total_students} Students ({len(all_names)} unique names) | "
            f"{db.query(Course).count()} Subjects | {db.query(CourseEnrollment).count()} Enrollments | "
            f"{db.query(AttendanceRecord).count()} Attendance | {db.query(Assignment).count()} Assignments | "
            f"{db.query(Submission).count()} Submissions | {db.query(Assessment).count()} Assessments | "
            f"{db.query(GradeRecord).count()} Grade Records | {db.query(Slot).count()} Slots | "
            f"{db.query(Appointment).count()} Appointments | {db.query(ScheduleItem).count()} Schedules | "
            f"{db.query(Notice).count()} Notices"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
