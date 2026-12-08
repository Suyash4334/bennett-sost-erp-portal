import random
import datetime as _dt
from typing import Dict, List, Optional, Set
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models import Appointment, User, Slot, CourseEnrollment
from ..schemas import AppointmentCreate, AppointmentStatusUpdate, AppointmentResponse
from ..auth import get_current_user

router = APIRouter(prefix="/api/appointments", tags=["Appointments"])

# Allowed status transitions. REJECTED / COMPLETED / CANCELLED are final.
ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    "PENDING": {"APPROVED", "REJECTED", "CANCELLED"},
    "APPROVED": {"COMPLETED", "CANCELLED"},
    "REJECTED": set(),
    "COMPLETED": set(),
    "CANCELLED": set(),
}


def assert_valid_transition(app: Appointment, new_status: str) -> None:
    """Raise 400/409 unless moving `app` to `new_status` is allowed."""
    if new_status not in ALLOWED_TRANSITIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{new_status}'. Allowed: {sorted(ALLOWED_TRANSITIONS)}",
        )
    if new_status not in ALLOWED_TRANSITIONS.get(app.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change an appointment from {app.status} to {new_status}.",
        )

def generate_appointment_code(db: Session) -> str:
    """
    B-03 FIX: Generate a unique appointment code with collision retry.
    B-16 FIX: Use the actual current year instead of hardcoded 2026.
    """
    year = _dt.datetime.utcnow().year
    for _ in range(10):  # max 10 retries
        rand_num = random.randint(1000, 99999)
        code = f"APP-{year}-{rand_num}"
        if not db.query(Appointment).filter(Appointment.appointment_code == code).first():
            return code
    raise HTTPException(status_code=500, detail="Could not generate a unique appointment code. Please try again.")

@router.get("/my", response_model=List[AppointmentResponse])
def get_my_appointments(
    status_filter: Optional[str] = None,
    year: Optional[int] = None,
    batch: Optional[str] = None,
    course_id: Optional[int] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = "date",
    order: Optional[str] = "desc",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Appointment).options(
        joinedload(Appointment.student),
        joinedload(Appointment.faculty),
        joinedload(Appointment.slot)
    )

    if current_user.role == "student":
        query = query.filter(Appointment.student_id == current_user.id)
    elif current_user.role == "faculty":
        query = query.filter(Appointment.faculty_id == current_user.id)
    # Admin can view all

    if status_filter and status_filter.upper() != "ALL":
        query = query.filter(Appointment.status == status_filter.upper())

    if course_id:
        enrolled_ids = [
            r[0] for r in db.query(CourseEnrollment.student_id).filter(CourseEnrollment.course_id == course_id).all()
        ]
        if not enrolled_ids:
            return []
        query = query.filter(Appointment.student_id.in_(enrolled_ids))

    if year or (batch and batch.upper() not in ("ALL", "ALL BATCHES")) or (search and search.strip()):
        query = query.join(User, Appointment.student_id == User.id)
        if year:
            query = query.filter(User.academic_year == year)
        if batch and batch.upper() not in ("ALL", "ALL BATCHES"):
            b_clean = batch.strip().upper()
            if b_clean.startswith("B") and len(b_clean) <= 3:
                query = query.filter(User.batch.like(f"%-{b_clean}"))
            else:
                query = query.filter(User.batch == b_clean)
        if search and search.strip():
            pat = f"%{search.strip()}%"
            query = query.filter(
                (Appointment.appointment_code.ilike(pat)) |
                (Appointment.purpose_category.ilike(pat)) |
                (Appointment.purpose_details.ilike(pat)) |
                (User.name.ilike(pat)) |
                (User.identifier.ilike(pat)) |
                (User.batch.ilike(pat))
            )

    appointments = query.order_by(Appointment.date.desc(), Appointment.id.desc()).all()

    sort_key = (sort_by or "date").lower()
    is_desc = (order or "desc").lower() == "desc"
    if sort_key in ("identifier", "roll"):
        appointments.sort(key=lambda a: (a.student.identifier if a.student else ""), reverse=is_desc)
    elif sort_key in ("name", "student_name"):
        appointments.sort(key=lambda a: (a.student.name.lower() if a.student else ""), reverse=is_desc)
    elif sort_key == "batch":
        appointments.sort(key=lambda a: (a.student.batch or "" if a.student else ""), reverse=is_desc)
    elif sort_key == "status":
        appointments.sort(key=lambda a: a.status, reverse=is_desc)
    else:
        appointments.sort(key=lambda a: (a.date, a.id), reverse=is_desc)

    return appointments

@router.get("/{appointment_id}", response_model=AppointmentResponse)
def get_appointment_detail(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    app = db.query(Appointment).options(
        joinedload(Appointment.student),
        joinedload(Appointment.faculty)
    ).filter(Appointment.id == appointment_id).first()

    if not app:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if current_user.role == "student" and app.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access forbidden")
    if current_user.role == "faculty" and app.faculty_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access forbidden")

    return app

@router.post("/book", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book_appointment(
    req: AppointmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "student" and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only students or admins can create appointment bookings")

    faculty = db.query(User).filter(User.id == req.faculty_id, User.role == "faculty").first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Selected faculty member not found")

    # Determine default venue from faculty cabin or mode
    default_venue = faculty.cabin_room or "Faculty Cabin"
    if req.meeting_mode == "ONLINE":
        default_venue = "Online Video Conference (Link will be provided upon approval)"
    elif req.meeting_mode == "LAB":
        default_venue = f"{faculty.department} Department Lab"

    new_app = Appointment(
        appointment_code=generate_appointment_code(db),
        student_id=current_user.id,
        faculty_id=faculty.id,
        slot_id=req.slot_id,
        date=req.date,
        time_slot=req.time_slot,
        purpose_category=req.purpose_category,
        purpose_details=req.purpose_details,
        urgency=req.urgency or "NORMAL",
        meeting_mode=req.meeting_mode or "CABIN",
        status="PENDING",
        cabin_or_link=default_venue,
    )

    db.add(new_app)
    db.commit()
    db.refresh(new_app)

    return new_app

@router.patch("/{appointment_id}/status", response_model=AppointmentResponse)
def update_appointment_status(
    appointment_id: int,
    req: AppointmentStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    app = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Appointment not found")

    new_status = req.status.strip().upper()

    if current_user.role == "faculty" and app.faculty_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only update appointments scheduled with you")
    elif current_user.role == "student":
        # Students can only cancel their own appointments
        if new_status != "CANCELLED" or app.student_id != current_user.id:
            raise HTTPException(status_code=403, detail="Students can only cancel their own appointments")

    assert_valid_transition(app, new_status)
    app.status = new_status
    if req.faculty_remarks is not None:
        app.faculty_remarks = req.faculty_remarks
    if req.cabin_or_link is not None:
        app.cabin_or_link = req.cabin_or_link

    db.commit()
    db.refresh(app)
    return app

@router.delete("/{appointment_id}/cancel")
def cancel_appointment(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    app = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Appointment not found")

    # B-04 / B-11 FIX: Both students and faculty must own the appointment to cancel it.
    if current_user.role == "student" and app.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot cancel another student's appointment")
    if current_user.role == "faculty" and app.faculty_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot cancel an appointment not scheduled with you")

    assert_valid_transition(app, "CANCELLED")
    app.status = "CANCELLED"
    db.commit()
    return {"message": "Appointment cancelled successfully", "id": appointment_id}
