from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User
from ..schemas import LoginRequest, Token, UserResponse
from ..auth import verify_password, create_access_token, get_current_user
from ..permissions import require_demo_mode

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/login", response_model=Token)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    # Search by identifier or email (case-insensitive)
    ident = req.identifier.strip()
    user = db.query(User).filter(
        (User.identifier.ilike(ident)) |
        (User.email.ilike(ident))
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Roll No / Faculty ID / Email or Password"
        )

    if not verify_password(req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Roll No / Faculty ID / Email or Password"
        )

    if user.status == "INACTIVE":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account has been deactivated.")

    access_token = create_access_token(
        data={"sub": user.identifier, "role": user.role, "user_id": user.id}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.get("/demo-users", dependencies=[Depends(require_demo_mode)])
def get_demo_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns quick demo switch users for fast evaluation.
    Dev-only: returns 404 unless ERP_DEMO_MODE=true; also requires a valid session token.
    Passwords are NOT returned in the response.
    """
    users = db.query(User).all()
    demo_list = []
    for u in users:
        demo_list.append({
            "id": u.id,
            "name": u.name,
            "identifier": u.identifier,
            "email": u.email,
            "role": u.role,
            "department": u.department,
            "designation": u.designation,
            "avatar_url": u.avatar_url,
            # NOTE: password intentionally omitted
        })
    return demo_list


class QuickSwitchRequest(BaseModel):
    target_user_id: int

@router.post("/quick-switch", response_model=Token, dependencies=[Depends(require_demo_mode)])
def quick_switch(
    req: QuickSwitchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    B-17 FIX: Authenticated session-switching endpoint.
    Requires a valid token (caller must already be logged in).
    Generates and returns a new token for the target user without requiring their password.
    Dev-only: returns 404 unless ERP_DEMO_MODE=true. Without that flag any logged-in
    user could impersonate an admin, so it must never be enabled in production.
    """
    target = db.query(User).filter(User.id == req.target_user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found")

    access_token = create_access_token(
        data={"sub": target.identifier, "role": target.role, "user_id": target.id}
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": target,
    }
