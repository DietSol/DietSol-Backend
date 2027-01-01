from datetime import datetime, timedelta, timezone
import hashlib

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from fastapi.security import OAuth2PasswordRequestForm

from api.core.database import get_db
from api.models.user import User
from api.schemas.auth import LoginRequest, ResetPasswordRequest
from api.core.security import hash_password, verify_password, create_access_token
from api.schemas.auth import ForgotPasswordRequest
from api.core.security import generate_password_reset_token
from api.core.config import settings
from api.services.email_service import send_email


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
def login(data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):

    email = str(data.username).lower()

    # 1. Find user
    user = db.scalar(
        select(User).where(User.email == email)
    )

    # 2. Verify credentials
    if not user or not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    # 3. Check account status
    if not user.is_active or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive"
        )

    # 4. Update last login
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    # 5. Generate JWT
    access_token = create_access_token(
        {"sub": str(user.id)}
    )

    return {
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "org_id": str(user.org_id)
        }
    }

@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    
    user = db.scalar(
        select(User).where(
            User.email == data.email,
            User.is_active.is_(True),
            User.deleted_at.is_(None)
        )
    )

    
    response = {
        "message": "If an account exists with this email, "
                   "a password reset link will be sent."
    }

    if not user:
        return response

    
    token, token_hash = generate_password_reset_token()

    
    user.password_reset_token_hash = token_hash
    user.password_reset_expires_at = (
        datetime.now(timezone.utc) + timedelta(minutes=15)
    )

    db.commit()

 
    reset_link = (
        f"{settings.FRONTEND_URL}/reset-password?token={token}"
    )

    # Send email
    html_content = f"""
        <h2>Password Reset - DietSol</h2>

        <p>Hello {user.full_name},</p>

        <p>We received a request to reset your DietSol password.</p>

        <p>
            <a href="{reset_link}"
               style="background-color:#166534;
                      color:white;
                      padding:12px 20px;
                      text-decoration:none;
                      border-radius:5px;">
                Reset Password
            </a>
        </p>

        <p>This link expires in 15 minutes.</p>

        <p>If you did not request this, please ignore this email.</p>
    """

    try:
        send_email(
            to_email=user.email,
            subject="Reset Your DietSol Password",
            html_content=html_content
        )
    except Exception:
        # Invalidate token if email delivery fails
        user.password_reset_token_hash = None
        user.password_reset_expires_at = None
        db.commit()

        raise HTTPException(
            status_code=503,
            detail="Unable to send password reset email. Please try again."
        )

    return response


@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
  
    token_hash = hashlib.sha256(data.token.encode()).hexdigest()
    user = db.scalar(
        select(User).where(
            User.password_reset_token_hash == token_hash,
            User.password_reset_expires_at > datetime.now(timezone.utc),
            User.deleted_at.is_(None)
        )
    )

    if not user:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired password reset link."
        )


    if len(data.new_password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=400,
            detail="Password must not exceed 72 UTF-8 bytes."
        )


    user.password_hash = hash_password(data.new_password)

  
    user.password_reset_token_hash = None
    user.password_reset_expires_at = None

    db.commit()

    return {
        "message": "Password reset successfully. Please log in."
    }